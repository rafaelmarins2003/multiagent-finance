"""English evidence notes, the notes presentation and presentation plumbing (OD-01/OD-02)."""

import json
import random

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

import mafin.agents.base as agent_base
from mafin.analysis import ExperimentSpec, load_experiment
from mafin.baselines.runner import resolve_presentation, run_baseline
from mafin.benchmark.release import RELEASES
from mafin.diagnosis.adapters import diagnosis_graph_state
from mafin.diagnosis.inputs import NUMERIC_UNITS, DiagnosisInput, input_digest
from mafin.diagnosis.notes import (
    DATE_STYLES,
    NUMBER_STYLES,
    TEMPLATES,
    render_note,
    template_key,
    trace_problems,
    with_notes,
)
from mafin.diagnosis.prompts import SYSTEM_PROMPT, packet_view, render_user_prompt
from mafin.diagnosis.rules import diagnose_deterministically
from mafin.research.note_extraction import extract, recovery
from tests.diagnosis_fixtures import v2_packets

RELEASE = RELEASES["0.2"]


@pytest.fixture(scope="module")
def development():
    workload = json.loads((RELEASE.directory / "workload-development.json").read_text())
    return [DiagnosisInput.model_validate(case["diagnosis_input"]) for case in workload["cases"]]


def test_packets_without_notes_keep_their_digest_and_serialization():
    packet = v2_packets()["dev-004"]
    assert "notes" not in packet.model_dump(mode="json")
    noted = with_notes(packet, seed="s")
    assert noted.notes is not None and input_digest(noted) != input_digest(packet)
    data = noted.model_dump(mode="json")
    data["notes"]["texts"].pop(next(iter(data["notes"]["texts"])))
    with pytest.raises(ValidationError, match="cover exactly"):
        DiagnosisInput.model_validate(data)


def test_every_note_traces_to_its_record_and_varies_in_form(development):
    keys, dates, numbers = set(), set(), set()
    for packet in development:
        for record in packet.evidence:
            note = packet.notes.texts[record.evidence_id]
            assert trace_problems(record, note) == []
            keys.add(template_key(record))
            dates.add("iso" if record.observation_date.isoformat() in note else "words")
            if record.unit in NUMERIC_UNITS:
                numbers.add("percent" if "%" in note else "fraction")
    assert keys <= set(TEMPLATES) and len(keys) >= 10
    assert dates == {"iso", "words"} and numbers == set(NUMBER_STYLES)


def test_trace_check_and_extractor_catch_a_wrong_value(development):
    packet = next(p for p in development if p.records("position_weight"))
    record = packet.records("position_weight")[0]
    note = render_note(record, random.Random(1))
    assert extract(record, note).recovered and trace_problems(record, note) == []
    wrong = record.model_copy(update={"value": "0.99"})
    assert trace_problems(wrong, note) and not extract(wrong, note).recovered
    assert len(DATE_STYLES) == 3


def test_template_aware_extractor_recovers_every_development_note(development):
    report = recovery(development)
    assert report["recovered"] == report["notes"] > 1000 and report["ambiguous"] == 0


def test_english_prompt_states_the_reference_conventions():
    for phrase in ("cites the scope declaration and its governing policy", "@assessment_plan",
                   "every position weight and every sector mapping",
                   "obligation's due date and status records",
                   "missing total-basis\nquantity", "unsupported_calculation if the same statistic",
                   "Records of other\nstatistics, such as asset returns, do not change the reason",
                   "Records of other metrics or\n  entities are not measurements of the check",
                   "When the plan defines no policy for the check, it is undetermined with\n"
                   "  missing_constraint",
                   "list every\nadmissibility failure together",
                   "Never record an observation from stale",
                   "even when no share record exists and the gap is scope_unknown",
                   "declaration's kind is \"unknown\"",
                   "the rules above still apply to the records that exist"):
        assert phrase in SYSTEM_PROMPT
    codes = ("missing_input", "missing_constraint", "stale_input", "future_evidence",
             "conflicting_sources", "scope_unknown", "incompatible_measurement",
             "unsupported_calculation", "incomplete_mapping")
    assert all(f"- {code}:" in SYSTEM_PROMPT for code in codes)


def test_notes_view_hides_record_fields_but_keeps_plan_and_ids(development):
    packet = development[0]
    view = packet_view(packet, "notes")
    assert "evidence" not in view and set(view) >= {"assessment_plan", "evidence_notes"}
    assert [n["evidence_id"] for n in view["evidence_notes"]] == [
        e.evidence_id for e in packet.evidence
    ]
    prompt = render_user_prompt(packet, "notes")
    assert '"value"' not in prompt and '"observation_date"' not in prompt
    assert "evidence_notes" not in render_user_prompt(packet, "structured")
    with pytest.raises(ValueError, match="needs a packet with evidence notes"):
        packet_view(v2_packets()["dev-004"], "notes")


def test_presentation_must_be_explicit_for_packets_with_notes(development):
    assert resolve_presentation(v2_packets()["dev-004"], None) == "structured"
    assert resolve_presentation(None, None) is None
    with pytest.raises(ValueError, match="choose presentation"):
        resolve_presentation(development[0], None)
    with pytest.raises(ValueError, match="only to v2"):
        resolve_presentation(None, "notes")


class PlanProvider:
    """Answers with the deterministic diagnosis of the case under test."""

    def __init__(self, packet):
        self.packet, self.prompts = packet, []

    def invoke(self, messages):
        self.prompts.append(messages[-1].content)
        output = diagnose_deterministically(self.packet).model_dump_json()
        return AIMessage(content=output, usage_metadata={
            "input_tokens": 10, "output_tokens": 5, "total_tokens": 15,
        })


def test_notes_runs_record_presentation_and_form_their_own_arm(development, monkeypatch, tmp_path):
    packet = development[0]
    provider = PlanProvider(packet)
    monkeypatch.setattr(agent_base, "make_chat", lambda model, temperature=0: provider)
    monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MODE", "manual")
    results = []
    for presentation in ("notes", "structured"):
        result = run_baseline("b1", diagnosis_graph_state(packet), case_id=packet.case_id,
                              trace_db_path=None, single_model="m", raise_errors=True,
                              presentation=presentation)
        assert result["presentation"] == presentation
        assert result["notes_version"] == packet.notes.version
        assert result["diagnosis"]["verification"]["outcome"] == "passed"
        results.append(result)
    assert "evidence_notes" in provider.prompts[0] and "evidence_notes" not in provider.prompts[1]

    path = tmp_path / "results.json"
    path.write_text(json.dumps({"results": results}, default=str))
    spec = ExperimentSpec(name="p", title="p", results=[str(path)], traces=[],
                          arms=["b1@notes", "b1@structured"], pre_manifest=True)
    data = load_experiment(spec, root=tmp_path, operational_only=True)
    assert sorted(arm for _, arm, _ in data.plan_items) == ["b1@notes", "b1@structured"]
