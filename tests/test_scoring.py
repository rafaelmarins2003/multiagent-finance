"""Reference-exact scoring, its components and the paired analysis (M08).

Fixtures are hand-checkable: a deterministic answer is scored, then one defect at a
time is introduced and only the expected gate, count or matrix cell moves.
"""

import json
from dataclasses import replace

import pytest

from mafin.analysis.scoring import (
    GATES,
    CaseScore,
    CheckScore,
    ScoringError,
    confusion,
    convention_family,
    counterfactual_scores,
    drop_checks,
    load_reference,
    paired_difference,
    precision_projection,
    rate_interval,
    repetition_stability,
    score_run,
    summarize,
    verifier_detection,
)
from mafin.benchmark.release import RELEASES
from mafin.diagnosis.outputs import build_record
from mafin.diagnosis.rules import diagnose_deterministically
from mafin.diagnosis.verification import diagnosis_artifact

DIRECTORY = RELEASES["0.2"].directory


@pytest.fixture(scope="module")
def reference():
    return load_reference(DIRECTORY, "development")


def row_for(reference, case_id, mutate=None, status="ok"):
    """A results row as a run writes it: the deterministic answer, optionally mutated,
    with its M06 verification, so the scorer sees what it sees in production."""
    packet = reference.packets[case_id]
    output = diagnose_deterministically(packet)
    if mutate is not None:
        record = build_record(packet, output).model_dump(mode="json")
        mutate(record)
        output = type(output).model_validate(record["output"])
    return {"case_id": case_id, "status": status,
            "diagnosis": diagnosis_artifact(packet, output)}


def test_the_deterministic_answer_is_reference_exact_on_every_development_case(reference):
    scores = [
        score_run(row_for(reference, case_id), reference, case_id, "rules")
        for case_id in sorted(reference.cases)
    ]
    summary = summarize(scores)
    assert summary["counts"]["exact"] == summary["planned_items"] == 103
    assert all(rate == 1.0 for rate in summary["check_rates"].values())
    assert summary["errors"] == dict.fromkeys(summary["errors"], 0)
    assert summary["operational"] == {"completed": 103, "failed": 0, "not_run": 0}


def test_a_wrong_state_moves_one_confusion_cell_and_its_own_gates(reference):
    case_id = "c-f041e43aca"  # every check is met in the reference

    def to_violated(record):
        record["output"]["checks"][0]["status"] = "violated"
        record["output"]["checks"][0]["observation_ids"] = []

    score = score_run(row_for(reference, case_id, to_violated), reference, case_id, "b1@notes")
    assert not score.exact and not score.exact_without_citations
    # The summary follows the checks, so a wrong state changes the alignment too. Gap
    # reasons and citations are judged on their own and stay correct.
    assert [gate for gate in GATES if not score.gates[gate]] == ["states", "summary"]
    checks = {check.check_id: check for check in score.checks}
    assert checks["k01"].false_violation and not checks["k01"].missed_violation
    assert checks["k01"].unwarranted_decision is False
    matrix = confusion([score])
    assert matrix["met"]["violated"] == 1 and matrix["met"]["met"] == len(score.checks) - 1
    errors = summarize([score])["errors"]
    assert errors["false_violations"] == 1 and errors["unnecessary_abstentions"] == 0
    assert errors["observations_omitted"] == 1 and errors["observation_errors"] == 0


def test_an_unnecessary_abstention_is_not_counted_as_a_missed_violation(reference):
    case_id = next(
        case for case, data in sorted(reference.cases.items())
        if any(check["status"] == "violated" for check in data["checks"])
    )
    violated = next(check["check_id"] for check in reference.cases[case_id]["checks"]
                    if check["status"] == "violated")

    def abstain(record):
        for check in record["output"]["checks"]:
            if check["check_id"] == violated:
                check.update(status="undetermined", observation_ids=[], gaps=[{
                    "reason": "missing_input", "required_input": "x", "resolution": "y",
                }])

    score = score_run(row_for(reference, case_id, abstain), reference, case_id, "b1@notes")
    errors = summarize([score])["errors"]
    assert errors["missed_violations"] == 1 and errors["unnecessary_abstentions"] == 1
    assert errors["false_violations"] == 0 and errors["unwarranted_decisions"] == 0
    assert confusion([score])["violated"]["undetermined"] == 1


def test_the_citation_gate_is_the_only_difference_in_the_sensitivity_endpoint(reference):
    case_id = "c-f041e43aca"

    def drop_a_citation(record):
        check = record["output"]["checks"][0]
        check["evidence_refs"] = check["evidence_refs"][:1]

    score = score_run(row_for(reference, case_id, drop_a_citation), reference, case_id, "b1")
    assert not score.exact and score.exact_without_citations
    assert [gate for gate in GATES if not score.gates[gate]] == ["citations"]
    summary = summarize([score])
    assert summary["errors"]["incomplete_support"] == 1
    assert summary["errors"]["unknown_citations"] == 0
    assert summary["counts"]["exact"] == 0 and summary["counts"]["exact_without_citations"] == 1


def test_extra_citations_are_precision_not_support_failures(reference):
    case_id = "c-f041e43aca"
    spare = sorted({e.evidence_id for e in reference.packets[case_id].evidence}
                   - set(reference.check(case_id, "k01")["support_sets"][0]))[0]

    def cite_more(record):
        record["output"]["checks"][0]["evidence_refs"].append(spare)

    score = score_run(row_for(reference, case_id, cite_more), reference, case_id, "b1")
    assert score.exact
    precision = summarize([score])["citation_precision"]
    assert precision["extra_refs_total"] == 1
    assert precision["checks_with_complete_support"] == len(score.checks)


def test_a_citation_absent_from_the_packet_fails_the_gate(reference):
    case_id = "c-f041e43aca"

    def cite_unknown(record):
        record["output"]["checks"][0]["evidence_refs"].append("e99")

    score = score_run(row_for(reference, case_id, cite_unknown), reference, case_id, "b1")
    assert not score.exact and not score.gates["citations"]
    assert summarize([score])["errors"]["unknown_citations"] == 1
    assert "unknown_evidence_ref" in score.findings


def test_a_wrong_gap_reason_fails_only_the_gap_gate(reference):
    case_id, check_id = next(
        (case, check["check_id"]) for case, data in sorted(reference.cases.items())
        for check in data["checks"]
        if check["status"] == "undetermined" and {g["reason"] for g in check["gaps"]} == {
            "missing_input"
        }
    )

    def wrong_reason(record):
        for check in record["output"]["checks"]:
            if check["check_id"] == check_id:
                check["gaps"] = [{"reason": "stale_input", "required_input": "x",
                                  "resolution": "y"}]

    score = score_run(row_for(reference, case_id, wrong_reason), reference, case_id, "b1")
    assert [gate for gate in GATES if not score.gates[gate]] == ["gaps"]
    assert summarize([score])["errors"]["gap_reason_errors"] == 1


def test_observation_bounds_and_stray_observations_fail_the_observation_gate(reference):
    case_id = "c-f041e43aca"

    def widen_bounds(record):
        record["output"]["observations"][0]["upper"] = "0.99"

    widened = score_run(row_for(reference, case_id, widen_bounds), reference, case_id, "b1")
    assert [gate for gate in GATES if not widened.gates[gate]] == ["observations"]
    assert summarize([widened])["errors"]["observation_errors"] == 1

    def groundless_observation(record):
        extra = dict(record["output"]["observations"][0])
        extra.update(observation_id="free-floating", metric="annualized_portfolio_volatility",
                     unit="annualized_fraction", lower="0.11", upper="0.11")
        record["output"]["observations"].append(extra)

    stray = score_run(row_for(reference, case_id, groundless_observation), reference, case_id, "b1")
    assert [gate for gate in GATES if not stray.gates[gate]] == ["observations"]
    assert all(check.observation_match for check in stray.checks)

    def copied_observation(record):
        extra = dict(record["output"]["observations"][0])
        extra["observation_id"] = "same-claim-again"
        record["output"]["observations"].append(extra)

    # An unlinked observation with a reference counterpart is not a groundless claim.
    assert score_run(row_for(reference, case_id, copied_observation), reference,
                     case_id, "b1").exact


def test_decimal_spellings_of_the_same_bound_match(reference):
    case_id = "c-f041e43aca"

    def respell(record):
        observation = record["output"]["observations"][0]
        observation["lower"] = f"{observation['lower']}0"
        observation["upper"] = f"{observation['upper']}0"

    assert score_run(row_for(reference, case_id, respell), reference, case_id, "b1").exact


def test_an_invalid_record_and_a_failed_or_missing_run_score_zero(reference):
    case_id = "c-f041e43aca"

    def drop_a_check(record):
        record["output"]["checks"] = record["output"]["checks"][1:]

    packet = reference.packets[case_id]
    invalid = build_record(
        packet, type(diagnose_deterministically(packet)).model_validate(
            {**json.loads(diagnose_deterministically(packet).model_dump_json()),
             "checks": diagnose_deterministically(packet).model_dump()["checks"][1:]}
        )
    ).model_dump(mode="json")
    assert invalid["validity"] == "invalid"
    score = score_run({"case_id": case_id, "status": "ok", "diagnosis": {"output": invalid}},
                      reference, case_id, "b1")
    assert not any(score.gates.values()) and score.outcome == "ok"
    assert score.checks[0].status is None

    failed = score_run({"case_id": case_id, "status": "error", "diagnosis": None},
                       reference, case_id, "b1")
    missing = score_run(None, reference, case_id, "b1")
    assert (failed.outcome, missing.outcome) == ("error", "not_run")
    summary = summarize([score, failed, missing])
    assert summary["operational"] == {"completed": 1, "failed": 1, "not_run": 1}
    assert summary["counts"]["exact"] == 0
    met_checks = sum(check["status"] == "met" for check in reference.cases[case_id]["checks"])
    # The invalid record answered every check but the dropped one; the other two runs
    # answered none.
    assert summary["confusion"]["met"]["missing"] == 2 * met_checks + 1


def test_a_record_from_another_packet_is_refused(reference):
    case_id, other = "c-f041e43aca", "c-2de7545b2e"
    row = row_for(reference, other)
    row["case_id"] = case_id
    with pytest.raises(ScoringError, match="another packet"):
        score_run(row, reference, case_id, "b1")


def test_the_final_split_is_not_loadable_here():
    with pytest.raises(ScoringError, match="frozen M11/M12 protocol"):
        load_reference(DIRECTORY, "final")


def make_score(case_id, portfolio, arm, exact, repetition=1):
    """A scored plan item with one check, for the paired and counterfactual tests."""
    check = CheckScore(
        case_id=case_id, check_id="k01", reference_status="met",
        status="met" if exact else "violated", reference_gaps=(), gaps=(), support=True,
        cited=("e01",), unknown_refs=(), extra_refs=0, minimal_support=1,
        observation_match=True, observation_asserted=True, observation_omitted=False,
        reference_observation=True,
    )
    return CaseScore(
        case_id=case_id, portfolio_id=portfolio, arm=arm, repetition=repetition, outcome="ok",
        gates=dict.fromkeys(GATES, exact), checks=(check,),
    )


def test_paired_difference_uses_portfolios_as_the_resampling_unit():
    left = [make_score(f"c{i}", f"p{i // 2}", "b2", exact=True) for i in range(4)]
    right = [make_score("c0", "p0", "b1", exact=True), make_score("c1", "p0", "b1", exact=False),
             make_score("c2", "p1", "b1", exact=False), make_score("c3", "p1", "b1", exact=False)]
    result = paired_difference(left, right, resamples=500, seed=1)
    assert (result["cases"], result["portfolios"]) == (4, 2)
    assert result["difference"] == pytest.approx(0.75)
    assert result["ci_low"] <= result["difference"] <= result["ci_high"]
    assert result["excluded_cases"] == []

    partial = paired_difference(left, right[:2], resamples=100, seed=1)
    assert partial["cases"] == 2 and partial["excluded_cases"] == ["c2", "c3"]

    with pytest.raises(ScoringError, match="share no case"):
        paired_difference(left, [make_score("zz", "pz", "b1", exact=True)], resamples=10)


def test_repetitions_of_a_case_are_averaged_before_pairing():
    left = [make_score("c0", "p0", "b2", exact=True, repetition=1),
            make_score("c0", "p0", "b2", exact=False, repetition=2)]
    right = [make_score("c0", "p0", "b1", exact=False, repetition=1)]
    result = paired_difference(left, right, resamples=100, seed=2)
    assert result["cases"] == 1 and result["difference"] == pytest.approx(0.5)


def test_counterfactual_transitions_need_both_cases_of_the_pair(reference):
    pair = reference.counterfactual_pairs[0]
    base, variant = pair["base_case_id"], pair["variant_case_id"]
    scores = [score_run(row_for(reference, case_id), reference, case_id, "rules")
              for case_id in (base, variant)]
    result = counterfactual_scores(scores, reference)
    assert result["changed_as_expected"] == result["changed_checks"] == len(
        pair["changed_check_ids"]
    )
    assert result["invariance_held"] == result["invariant_checks"] == len(
        pair["invariant_check_ids"]
    )
    assert f"{reference.counterfactual_pairs[1]['base_case_id']}->" in " ".join(
        result["unusable_pairs"]
    ) or result["unusable_pairs"]


def test_counterfactuals_keep_each_repetition_and_do_not_cross_pair_them(reference):
    pair = reference.counterfactual_pairs[0]
    base, variant = pair["base_case_id"], pair["variant_case_id"]
    first = [score_run(row_for(reference, case), reference, case, "rules", repetition=1)
             for case in (base, variant)]
    second = [replace(score, repetition=2) for score in first]
    single = counterfactual_scores(first, reference)
    double = counterfactual_scores(first + second, reference)
    assert double["pairs"] == 2 * single["pairs"]
    assert double["changed_checks"] == 2 * single["changed_checks"]
    assert double["invariant_checks"] == 2 * single["invariant_checks"]
    assert set(double["by_repetition"]) == {"1", "2"}
    assert counterfactual_scores([first[0], second[1]], reference)["pairs"] == 0
    with pytest.raises(ScoringError, match="duplicate counterfactual"):
        counterfactual_scores(first + first, reference)


def test_the_convention_family_is_computed_and_can_be_excluded(reference):
    members = convention_family(reference)["conflict_agreed_resolution"]
    assert {"case_id": "c-a13cf49780", "check_id": "k04", "agreed_status": "met"} in members
    assert all(reference.check(m["case_id"], m["check_id"])["status"] == "undetermined"
               for m in members)

    case_id, check_id = members[0]["case_id"], members[0]["check_id"]

    def answer_the_agreed_state(record):
        for check in record["output"]["checks"]:
            if check["check_id"] == check_id:
                check.update(status=members[0]["agreed_status"], gaps=[])

    score = score_run(row_for(reference, case_id, answer_the_agreed_state), reference,
                      case_id, "b1")
    assert not score.exact
    [trimmed] = drop_checks([score], {f"{case_id}/{check_id}"})
    assert trimmed.gates["states"] and trimmed.gates["gaps"]
    assert len(trimmed.checks) == len(score.checks) - 1
    assert summarize([trimmed])["planned_checks"] == len(score.checks) - 1


def test_the_verifier_is_measured_as_a_detector_not_as_a_correction(reference):
    case_id = "c-f041e43aca"

    def wrong_state(record):
        record["output"]["checks"][0]["status"] = "violated"
        record["output"]["checks"][0]["observation_ids"] = []

    caught = score_run(row_for(reference, case_id, wrong_state), reference, case_id, "b1")
    passed = score_run(row_for(reference, case_id), reference, case_id, "b1")
    assert (caught.verification, passed.verification) == ("failed", "passed")
    assert not caught.exact and passed.exact

    detector = verifier_detection([caught, passed])
    assert detector["caught"] == 1 and detector["agreed_pass"] == 1
    assert detector["missed"] == detector["false_alarm"] == 0
    assert detector["detection_rate"] == 1.0 and detector["flag_precision"] == 1.0

    # The verifier recomputes the same rules from the packet, so on this benchmark it
    # also flags a citation miss. Its informative failure mode is the false alarm,
    # not the miss.
    def drop_a_citation(record):
        check = record["output"]["checks"][1]
        check["evidence_refs"] = check["evidence_refs"][:1]

    cited_short = score_run(row_for(reference, case_id, drop_a_citation), reference, case_id, "b1")
    combined = verifier_detection([caught, passed, cited_short])
    assert cited_short.verification == "failed" and not cited_short.exact
    assert combined["caught"] == 2 and combined["missed"] == 0
    assert combined["records_judged"] == 3 and combined["without_verification"] == 0

    # An omitted observation is outside the endpoint's gate 5 and inside M06's scope
    # only when the record claims one, so both accept it: agreement, not detection.
    def omit_the_observation(record):
        record["output"]["checks"][0]["observation_ids"] = []
        record["output"]["observations"] = [
            observation for observation in record["output"]["observations"]
            if observation["observation_id"] != "rule:k01"
        ]

    quiet = score_run(row_for(reference, case_id, omit_the_observation), reference, case_id, "b1")
    assert quiet.exact and quiet.verification == "passed"

    # A run that never produced a record is excluded, not counted as agreement.
    absent = verifier_detection([score_run(None, reference, case_id, "b1")])
    assert absent["records_judged"] == 0 and absent["without_verification"] == 1
    assert absent["detection_rate"] is None


def test_failed_runs_are_charged_and_unexecuted_runs_do_not_invent_spending(reference):
    case_id = "c-f041e43aca"
    ok_row = {**row_for(reference, case_id), "end_to_end_seconds": 2,
              "execution_summary": {"total_llm_calls": 1},
              "operational": {"tokens": {"output_tokens": {"total": 100}}}}
    failed_row = {"case_id": case_id, "status": "error", "diagnosis": None,
                  "end_to_end_seconds": 90, "execution_summary": {"total_llm_calls": 2},
                  "operational": {"tokens": {"output_tokens": {"total": 32768}},
                                  "failed_attempts": 2},
                  "attempts": [{"response_metadata": {"done_reason": "length"}}] * 2}
    scores = [score_run(row, reference, case_id, "b1") for row in (ok_row, failed_row, None)]
    spent = summarize(scores)["budget"]
    assert spent["items_measured"] == 2 and spent["failed_items_measured"] == 1
    assert spent["output_tokens_total"] == 32868
    assert spent["llm_calls_total"] == 3 and spent["seconds_total"] == 92
    assert spent["failed_attempts"] == spent["length_stops"] == 2
    assert not scores[1].exact and not scores[2].exact
    # Removing a convention-sensitive check never removes expenditure or telemetry.
    assert summarize(drop_checks(scores, set()))["budget"] == spent

    # A failed request with unknown usage makes the total unknown, not cheaper.
    failed_row["operational"]["tokens"]["output_tokens"]["total"] = None
    unknown = score_run(failed_row, reference, case_id, "b1")
    spent = summarize([scores[0], unknown])["budget"]
    assert spent["output_tokens_total"] is None
    assert spent["output_tokens_unknown_items"] == 1


def test_a_single_arm_rate_is_bounded_by_the_same_portfolio_clustering():
    # Two portfolios, one exact each: the rate is 0.5 and the interval must admit
    # both all-exact and none-exact resamples, because there are only two clusters.
    scores = [make_score("c0", "p0", "b1", exact=True), make_score("c1", "p0", "b1", exact=True),
              make_score("c2", "p1", "b1", exact=False), make_score("c3", "p1", "b1", exact=False)]
    interval = rate_interval(scores, resamples=2000, seed=7)
    assert (interval["cases"], interval["portfolios"]) == (4, 2)
    assert interval["rate"] == pytest.approx(0.5)
    assert (interval["ci_low"], interval["ci_high"]) == (0.0, 1.0)
    assert interval["half_width"] == pytest.approx(0.5)


def test_repetition_stability_counts_disagreement_between_repetitions_only():
    stable = [make_score("c0", "p0", "b1", exact=True, repetition=index) for index in (1, 2, 3)]
    unstable = [make_score("c1", "p0", "b1", exact=index == 1, repetition=index)
                for index in (1, 2, 3)]
    single = [make_score("c2", "p1", "b1", exact=False)]
    report = repetition_stability(stable + unstable + single)
    assert report["cases_with_repetitions"] == 2  # the one-repetition case is not counted
    assert report["repetitions_per_case"] == [3]
    assert report["unstable_cases"] == 1
    # c0 never disagrees; c1 disagrees in 2 of its 3 repetition pairs.
    assert report["mean_pairwise_disagreement"] == pytest.approx((0 + 2 / 3) / 2)


def test_the_projection_scales_the_observed_spread_by_the_root_of_the_sample():
    # Four portfolios, paired differences 1, 1, 0, 0: the spread is what the pilot saw.
    left = [make_score(f"c{index}", f"p{index}", "b3h", exact=True) for index in range(4)]
    right = [make_score(f"c{index}", f"p{index}", "b1", exact=index >= 2) for index in range(4)]
    projection = precision_projection(left, right, portfolio_counts=(4, 16), margins=(0.1,),
                                      resamples=500, seed=3)
    assert projection["quantity"] == "paired_difference"
    assert projection["observed"] == pytest.approx(0.5)
    assert projection["between_portfolio_sd"] == pytest.approx(0.577, abs=0.001)
    quadrupled = {row["portfolios"]: row["half_width"] for row in projection["projection"]}
    assert quadrupled[16] == pytest.approx(quadrupled[4] / 2)  # four times the sample, half as wide
    assert projection["between_portfolio_sd_upper"] >= projection["between_portfolio_sd"] * 0.5
    needed = projection["portfolios_for_margin"][0]
    assert needed["portfolios_conservative"] >= needed["portfolios"] > 0

    single = precision_projection(left, portfolio_counts=(4,), resamples=100, seed=3)
    assert single["quantity"] == "rate" and single["right"] is None

    with pytest.raises(ScoringError, match="at least three portfolios"):
        precision_projection(left[:2], right[:2], resamples=10)
