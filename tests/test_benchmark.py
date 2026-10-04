"""Synthetic benchmark release: reproducibility, split separation, leakage and pairs."""

import json
import re
from pathlib import Path

import pytest

from mafin.benchmark import interventions
from mafin.benchmark.release import (
    NOTE_FORBIDDEN,
    RELEASES,
    SPLITS,
    release_files,
    verify_release,
)
from mafin.benchmark.sampling import PARTITION, STATES, UNKNOWN_SCOPE
from mafin.diagnosis.inputs import FUNDING_ASSIGNMENTS, DiagnosisInput, input_digest
from mafin.diagnosis.outputs import ModelDiagnosis, build_record
from scripts.run_baselines import _cases_from_workload


@pytest.fixture(scope="module", params=sorted(RELEASES))
def release(request):
    return RELEASES[request.param]


@pytest.fixture(scope="module")
def files(release):
    return {name: json.loads(text) for name, text in release_files(release).items()}


def test_committed_release_matches_a_fresh_regeneration(release):
    assert verify_release(release.directory, release) == []


def test_manifest_checksums_cover_every_data_file(files):
    manifest = files["manifest.json"]
    assert set(manifest["sha256"]) == set(files) - {"manifest.json"}


def test_splits_share_no_portfolio_case_or_composition(files):
    index = files["index.json"]
    by_split = {split: [p for p in index["portfolios"] if p["split"] == split] for split in SPLITS}
    for first in SPLITS:
        for second in SPLITS:
            if first < second:
                a, b = by_split[first], by_split[second]
                assert not {p["composition"] for p in a} & {p["composition"] for p in b}
                assert not {p["portfolio_id"] for p in a} & {p["portfolio_id"] for p in b}
    cases = [c["case_id"] for c in index["cases"]]
    assert len(cases) == len(set(cases))


def test_public_m03_compositions_stay_in_development():
    m03_like = {("positions",), ("positions", "volatility"), ("positions", "equity"),
                (UNKNOWN_SCOPE,)}
    for split in ("pilot", "final"):
        assert not m03_like & set(PARTITION[split])


def test_every_split_covers_every_component_state(files):
    for split in SPLITS:
        seen = {
            (component, state)
            for p in files["index.json"]["portfolios"] if p["split"] == split
            for component, state in p["component_states"].items()
        }
        for component, states in STATES.items():
            assert {(component, state) for state in states} <= seen, (split, component)


def packets(files, split):
    return [DiagnosisInput.model_validate(c["diagnosis_input"])
            for c in files[f"workload-{split}.json"]["cases"]]


# Construction labels only; values of the v2 vocabulary (e.g. other_resources) are inputs.
CONSTRUCTION_WORDS = ({state for states in STATES.values() for state in states} | set(
    interventions.INTERVENTIONS
) | {"base", "variant", "violated", "undetermined", "not_applicable", "intervention",
     "portfolio_id", UNKNOWN_SCOPE}) - set(FUNDING_ASSIGNMENTS)


def strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


def test_inputs_carry_no_labels_or_construction_names(files, release):
    pattern = re.compile(r"\b(" + "|".join(sorted(CONSTRUCTION_WORDS)) + r")\b")
    for split in SPLITS:
        for case in files[f"workload-{split}.json"]["cases"]:
            assert re.fullmatch(r"c-[0-9a-f]{10}", case["case_id"])
            packet = case["diagnosis_input"]
            assert all(re.fullmatch(r"e\d{2}", e["evidence_id"]) for e in packet["evidence"])
            assert all(re.fullmatch(r"k\d{2}", i["check_id"]) for i in packet["assessment_plan"])
            leaked = {m.group(0) for text in strings(packet) for m in pattern.finditer(text)}
            assert not leaked, (case["case_id"], leaked)
            if release.notes:
                notes = packet["notes"]["texts"].values()
                assert not {w for note in notes for w in NOTE_FORBIDDEN if w in note.lower()}


def test_every_packet_is_valid_and_labeled_by_digest(files):
    for split in SPLITS:
        labels = {c["case_id"]: c for c in files[f"labels-{split}.json"]["cases"]}
        for packet in packets(files, split):
            label = labels[packet.case_id]
            assert label["input_sha256"] == input_digest(packet)
            assert [c["check_id"] for c in label["checks"]] == [
                i.check_id for i in packet.assessment_plan
            ]


def test_counterfactual_pairs_keep_the_other_evidence(files):
    index = files["index.json"]
    inputs = {
        c["case_id"]: c["diagnosis_input"]
        for split in SPLITS for c in files[f"workload-{split}.json"]["cases"]
    }
    labels = {
        c["case_id"]: {k["check_id"]: k["status"] for k in c["checks"]}
        for split in SPLITS for c in files[f"labels-{split}.json"]["cases"]
    }
    assert len(index["counterfactual_pairs"]) > 200
    for pair in index["counterfactual_pairs"]:
        base, variant = inputs[pair["base_case_id"]], inputs[pair["variant_case_id"]]
        before, after = labels[pair["base_case_id"]], labels[pair["variant_case_id"]]
        assert base["assessment_plan"] and [c["check_id"] for c in base["assessment_plan"]] == [
            c["check_id"] for c in variant["assessment_plan"]
        ]
        assert all(before[k] != after[k] for k in pair["changed_check_ids"])
        assert all(before[k] == after[k] for k in pair["invariant_check_ids"])
        if pair["intervention"] in interventions.INVARIANT:
            assert pair["changed_check_ids"] == []
        if pair["intervention"] == "profile_label":
            assert base["evidence"] == variant["evidence"]
            assert base.get("notes") == variant.get("notes")
            assert base["profile"] != variant["profile"]
        if base.get("notes"):
            # A record that did not change keeps exactly the same note.
            same = {e["evidence_id"] for e in base["evidence"] if e in variant["evidence"]}
            assert all(base["notes"]["texts"][key] == variant["notes"]["texts"][key]
                       for key in same)
        else:
            changed = [e for e in variant["evidence"] if e not in base["evidence"]]
            removed = [e for e in base["evidence"] if e not in variant["evidence"]]
            assert len(changed) + len(removed) <= 4, pair["detail"]


def test_reference_answers_round_trip_through_the_v2_record(files):
    for split in ("development", "pilot"):
        labels = {c["case_id"]: c for c in files[f"labels-{split}.json"]["cases"]}
        for packet in packets(files, split)[:20]:
            label = labels[packet.case_id]
            output = {
                "observations": [
                    {"observation_id": f"o-{c['check_id']}", "derivation": "reference",
                     **c["observation"]}
                    for c in label["checks"] if c["observation"]
                ],
                "checks": [
                    {"check_id": c["check_id"], "status": c["status"],
                     "observation_ids": [f"o-{c['check_id']}"] if c["observation"] else [],
                     "evidence_refs": c["support_sets"][0],
                     "gaps": [{**g, "resolution": "reference"} for g in c["gaps"]],
                     "rationale": "reference"}
                    for c in label["checks"]
                ],
                "explanation": "reference",
            }
            record = build_record(packet, ModelDiagnosis.model_validate(output))
            assert record.validity == "valid" and record.findings == []
            assert record.summary.model_dump() == label["summary"]


def test_final_split_requires_explicit_permission(release):
    final = Path(release.directory) / "workload-final.json"
    with pytest.raises(ValueError, match="final evaluation split"):
        _cases_from_workload(final, case_id=None, limit_cases=1)
    assert len(_cases_from_workload(final, case_id=None, limit_cases=1,
                                    allow_final_split=True)) == 1
