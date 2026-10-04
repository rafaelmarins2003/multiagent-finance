"""Runner arms under the v2 contract: rule control, self-consistency, decomposition (M09).

Every test runs offline against a scripted provider, so what is measured is the arm's
composition rule, not a model.
"""

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

import mafin.agents.base as agent_base
from mafin.analysis.scoring import load_reference, score_run
from mafin.baselines.aggregate import aggregate_constraint_wise
from mafin.baselines.control import CONTROL_VERSION, diagnose_with_rules
from mafin.baselines.decomposition import (
    DECOMPOSITION_PROMPT_VERSION,
    ChallengeSet,
    families,
    moderator_deviations,
    restrict_packet,
)
from mafin.baselines.refine import MAX_REFINE_ROUNDS, REFINE_PROMPT_VERSION
from mafin.baselines.review import REVIEW_PROMPT_VERSION
from mafin.baselines.runner import run_baseline
from mafin.benchmark.release import RELEASES
from mafin.config import resolve_baseline_route
from mafin.diagnosis.adapters import diagnosis_graph_state
from mafin.diagnosis.prompts import SYSTEM_PROMPT
from mafin.diagnosis.rules import diagnose_deterministically

DIRECTORY = RELEASES["0.2"].directory


@pytest.fixture(scope="module")
def reference():
    return load_reference(DIRECTORY, "development")


@pytest.fixture
def case(reference):
    """A case whose plan spans two families, so decomposition has something to divide."""
    case_id = next(
        candidate for candidate in sorted(reference.cases)
        if len(families(reference.packets[candidate])) >= 2
    )
    return case_id, reference.packets[case_id]


def run(baseline, packet, case_id, **kwargs):
    return run_baseline(baseline, diagnosis_graph_state(packet), case_id=case_id,
                        trace_db_path=None, single_model="m", presentation="notes",
                        raise_errors=True, **kwargs)


class ScriptedProvider:
    """Answers each role from the deterministic truth, with optional per-call edits."""

    def __init__(self, truth, edit=None, feedback=None):
        self.truth, self.edit, self.prompts = truth, edit, []
        self.system_prompts = []
        self.feedback = feedback or (lambda index: ChallengeSet(concerns=[]))

    def invoke(self, messages):
        prompt = messages[-1].content
        self.prompts.append(prompt)
        self.system_prompts.append(messages[0].content)
        index = len(self.prompts)
        if "Your feedback:" in prompt:  # the Self-Refine revision stage
            answer = self.truth.model_copy(deep=True)
            if self.edit:
                self.edit("revision", index, answer)
            payload = answer.model_dump_json()
        elif "Your answer:" in prompt:  # the Self-Refine feedback stage
            payload = self.feedback(index).model_dump_json()
        elif "Checks under review" in prompt:
            ids = self._ids(prompt, "Checks under review:")
            payload = ChallengeSet(concerns=[
                {"check_id": ids[0], "concern": "check the cited weight",
                 "evidence_refs": ["e01"]},
            ]).model_dump_json()
        elif "Analyst answers:" in prompt:
            answer = self.truth.model_copy(deep=True)
            if self.edit:
                self.edit("moderator", index, answer)
            payload = answer.model_dump_json()
        else:
            answer = self.truth.model_copy(deep=True)
            role = "single"
            if "Your checks" in prompt:  # one analyst of a decomposition arm
                role = "analyst"
                ids = self._ids(prompt, "Your checks")
                answer.checks = [check for check in answer.checks if check.check_id in ids]
                linked = {link for check in answer.checks for link in check.observation_ids}
                answer.observations = [
                    observation for observation in answer.observations
                    if observation.observation_id in linked
                ]
            if self.edit:
                self.edit(role, index, answer)
            payload = answer.model_dump_json()
        return AIMessage(content=payload, usage_metadata={
            "input_tokens": 10, "output_tokens": 5, "total_tokens": 15,
        })

    @staticmethod
    def _ids(prompt, marker):
        block = prompt.split(marker)[1]
        return [line[2:].split(":")[0] for line in block.splitlines() if line.startswith("- ")]


@pytest.fixture
def provider(monkeypatch):
    def install(truth, edit=None, feedback=None):
        scripted = ScriptedProvider(truth, edit, feedback)
        monkeypatch.setattr(agent_base, "make_chat", lambda model, temperature=0: scripted)
        monkeypatch.setattr(agent_base, "STRUCTURED_OUTPUT_MODE", "manual")
        return scripted
    return install


def test_the_rule_control_answers_without_a_model_call_and_is_reference_exact(reference, case):
    case_id, packet = case
    result = run("r0", packet, case_id)
    assert result["execution_summary"]["total_llm_calls"] == 0
    assert result["operational"]["tokens"]["total_tokens"] == {
        "observed": 0, "missing_attempts": 0, "total": 0,
    }
    assert result["diagnosis"]["model"] is None
    assert result["diagnosis"]["control_version"] == CONTROL_VERSION
    assert result["diagnosis"]["verification"]["outcome"] == "passed"
    assert score_run(result, reference, case_id, "r0@notes").exact
    assert resolve_baseline_route("r0", single_model="m")["roles"] == {}


def test_the_control_keeps_the_rule_answer_and_changes_only_the_prose(case):
    _, packet = case
    rules, control = diagnose_deterministically(packet), diagnose_with_rules(packet)
    assert [check.model_dump(exclude={"rationale"}) for check in control.checks] == [
        check.model_dump(exclude={"rationale"}) for check in rules.checks
    ]
    assert [o.model_dump() for o in control.observations] == [
        o.model_dump() for o in rules.observations
    ]
    assert control.explanation != rules.explanation and CONTROL_VERSION in control.explanation
    assert "does not establish that the financial situation as a whole is suitable" in (
        control.explanation
    )


def test_self_consistency_is_only_a_sample_count_variation_of_the_single_agent(
    reference, case, provider
):
    case_id, packet = case
    truth = diagnose_with_rules(packet)
    first = next(item.check_id for item in packet.assessment_plan)

    def flip_the_second_sample(role, index, answer):
        if index == 2:
            for check in answer.checks:
                if check.check_id == first:
                    check.status = "violated"
                    check.observation_ids = []

    scripted = provider(truth, flip_the_second_sample)
    result = run("b2", packet, case_id, self_consistency_samples=3)
    assert len(result["samples"]) == 3 and result["execution_summary"]["total_llm_calls"] == 3
    # The prompts are those of the single agent: no role addendum, same rendered packet.
    assert scripted.prompts[0] == scripted.prompts[1]
    assert "Your checks" not in scripted.prompts[0]

    votes = result["diagnosis"]["aggregation"]["checks"][first]
    assert votes["votes"] == {"met|": 2, "violated|": 1} and votes["tie"] is False
    assert votes["source"] == "sample-1"
    assert score_run(result, reference, case_id, "b2@notes").exact


def test_a_tie_goes_to_the_earliest_answer_and_is_recorded(case):
    _, packet = case
    truth = diagnose_with_rules(packet)
    first = next(item.check_id for item in packet.assessment_plan)
    other = truth.model_copy(deep=True)
    for check in other.checks:
        if check.check_id == first:
            check.status = "violated"
            check.observation_ids = []
    aggregate, table = aggregate_constraint_wise(packet, [truth, other],
                                                 labels=["sample-1", "sample-2"])
    decided = {check.check_id: check.status for check in aggregate.checks}
    assert decided[first] == "met"
    assert table["checks"][first]["tie"] is True and table["tie_checks"] == 1
    assert table["checks"][first]["source"] == "sample-1"
    # Nothing is synthesized: every aggregated check came from one answer, with only
    # its observation links renamed to the answer that produced them.
    sources = {check.check_id: check for check in (*other.checks, *truth.checks)}
    for check in aggregate.checks:
        source = sources[check.check_id]
        assert check.model_dump(exclude={"observation_ids"}) == source.model_dump(
            exclude={"observation_ids"}
        )
        assert check.observation_ids == [
            f"sample-1:{link}" for link in source.observation_ids
        ]


def test_aggregation_leaves_out_a_check_nobody_answered(case):
    _, packet = case
    truth = diagnose_with_rules(packet)
    partial = truth.model_copy(deep=True)
    dropped = partial.checks.pop().check_id
    aggregate, table = aggregate_constraint_wise(packet, [partial])
    assert dropped not in {check.check_id for check in aggregate.checks}
    assert table["checks"][dropped] == {"votes": {}, "winner": None, "tie": False, "source": None}
    with pytest.raises(ValueError, match="at least one answer"):
        aggregate_constraint_wise(packet, [])


def test_decomposition_divides_the_plan_and_hands_evidence_ids_to_the_moderator(
    reference, case, provider
):
    case_id, packet = case
    assignments = families(packet)
    assert sorted(check for ids in assignments.values() for check in ids) == sorted(
        item.check_id for item in packet.assessment_plan
    )
    scripted = provider(diagnose_with_rules(packet))
    result = run("b3h", packet, case_id)

    decomposition = result["diagnosis"]["decomposition"]
    assert decomposition["prompt_version"] == DECOMPOSITION_PROMPT_VERSION
    assert decomposition["families"] == assignments and decomposition["debate"] is False
    assert result["execution_summary"]["total_llm_calls"] == len(assignments) + 1
    for family, report in decomposition["analysts"].items():
        assert report["answered_checks"] == assignments[family]
        assert report["extra_checks"] == [] and report["missing_checks"] == []
        assert report["cited_evidence"]
    moderator_prompt = next(p for p in scripted.prompts if "Analyst answers:" in p)
    handoff = moderator_prompt.split("Analyst answers:")[1]
    for family, report in decomposition["analysts"].items():
        assert family in handoff
        assert all(ref in handoff for ref in report["cited_evidence"])
    assert score_run(result, reference, case_id, "b3h@notes").exact


def test_a_moderator_that_departs_from_an_analyst_is_recorded_not_repaired(
    reference, case, provider
):
    case_id, packet = case
    truth = diagnose_with_rules(packet)
    first = next(item.check_id for item in packet.assessment_plan)

    def moderator_overrides(role, index, answer):
        if role == "moderator":
            for check in answer.checks:
                if check.check_id == first:
                    check.status = "violated"
                    check.observation_ids = []

    provider(truth, moderator_overrides)
    result = run("b3h", packet, case_id)
    [deviation] = result["diagnosis"]["decomposition"]["moderator_deviations"]
    assert deviation["check_id"] == first
    assert (deviation["analyst_status"], deviation["moderator_status"]) == ("met", "violated")
    record = result["diagnosis"]["output"]["output"]
    answered = {check["check_id"]: check["status"] for check in record["checks"]}
    assert answered[first] == "violated"  # the arm's answer stands as produced
    assert not score_run(result, reference, case_id, "b3h@notes").exact


def test_the_debate_variant_adds_one_challenge_and_one_revision_per_family(case, provider):
    case_id, packet = case
    scripted = provider(diagnose_with_rules(packet))
    result = run("b4h", packet, case_id)
    assignments = families(packet)
    assert result["execution_summary"]["total_llm_calls"] == 3 * len(assignments) + 1
    decomposition = result["diagnosis"]["decomposition"]
    assert decomposition["debate"] is True
    for family in assignments:
        report = decomposition["analysts"][family]
        assert len(report["concerns"]) == 1
        assert report["revised"]["answered_checks"] == assignments[family]
    assert sum("Reviewer concerns" in prompt for prompt in scripted.prompts) == len(assignments)


def test_every_agent_of_a_decomposition_arm_receives_the_shared_task_definition(case, provider):
    from mafin.diagnosis.prompts import SYSTEM_PROMPT

    case_id, packet = case
    provider(diagnose_with_rules(packet))
    run("b4h", packet, case_id)
    from mafin.baselines.decomposition import (
        ChallengerAgent,
        FamilyAnalystAgent,
        ModeratorAgent,
    )
    for agent in (FamilyAnalystAgent("position_limits", model="m"),
                  ChallengerAgent(model="m"), ModeratorAgent(model="m")):
        assert agent.system_prompt.count(SYSTEM_PROMPT) == 1


def test_moderator_deviations_report_a_check_no_analyst_owned(case, provider):
    _, packet = case
    truth = diagnose_with_rules(packet)
    reports = {"one": truth.model_copy(deep=True)}
    reports["one"].checks = reports["one"].checks[1:]
    deviations = moderator_deviations(reports, truth)
    assert deviations[0]["check_id"] == truth.checks[0].check_id
    assert deviations[0]["analyst_status"] is None


def test_self_refine_generates_criticizes_and_revises_with_one_model(reference, case, provider):
    case_id, packet = case
    truth = diagnose_with_rules(packet)
    first = next(item.check_id for item in packet.assessment_plan)

    def wrong_first_answer(role, index, answer):
        if role == "single":  # only the initial generation is wrong
            for check in answer.checks:
                if check.check_id == first:
                    check.status = "violated"
                    check.observation_ids = []

    def feedback(index):
        concerns = [] if index > 2 else [
            {"check_id": first, "concern": "the packet does not support this state",
             "evidence_refs": ["e01"]},
        ]
        return ChallengeSet(concerns=concerns)

    provider(truth, wrong_first_answer, feedback)
    result = run("x1", packet, case_id)

    refinement = result["diagnosis"]["refinement"]
    assert refinement["prompt_version"] == REFINE_PROMPT_VERSION
    assert refinement["review_prompt_version"] == REVIEW_PROMPT_VERSION
    assert refinement["rounds_run"] == 2 and refinement["stopped_by"] == "no_concerns"
    assert result["execution_summary"]["total_llm_calls"] == 4
    [change] = refinement["rounds"][0]["changed_checks"]
    assert change == {"check_id": first, "from": "violated|", "to": "met|"}
    assert refinement["rounds"][1]["concerns"] == [] and not refinement["rounds"][1]["revised"]

    # Both ends are kept: a refinement that made things worse would be visible.
    initial = {check["check_id"]: check["status"]
               for check in result["diagnosis"]["initial_output"]["checks"]}
    assert initial[first] == "violated"
    assert score_run(result, reference, case_id, "x1@notes").exact


def test_self_refine_stops_at_the_declared_round_limit(case, provider):
    case_id, packet = case
    truth = diagnose_with_rules(packet)
    first = next(item.check_id for item in packet.assessment_plan)
    provider(truth, None, lambda index: ChallengeSet(concerns=[
        {"check_id": first, "concern": "look again", "evidence_refs": ["e01"]},
    ]))
    result = run("x1", packet, case_id)
    refinement = result["diagnosis"]["refinement"]
    assert refinement["rounds_run"] == MAX_REFINE_ROUNDS == refinement["max_rounds"]
    assert refinement["stopped_by"] == "round_limit"
    assert result["execution_summary"]["total_llm_calls"] == 1 + 2 * MAX_REFINE_ROUNDS


@pytest.mark.parametrize("arm,marker", [("x1", "Your answer:"),
                                       ("b4h", "Checks under review:")])
def test_reviewer_requests_do_not_also_request_a_full_diagnosis(case, provider, arm, marker):
    case_id, packet = case
    scripted = provider(diagnose_with_rules(packet))
    result = run(arm, packet, case_id)
    reviews = [(system, prompt) for system, prompt in
               zip(scripted.system_prompts, scripted.prompts, strict=True) if marker in prompt]
    assert reviews
    for system, prompt in reviews:
        # Reviewer role is explicit; the complete shared task remains its criteria.
        assert system.startswith("You audit an existing diagnosis.")
        contract = system.split("<diagnosis_contract>\n")[1].split("\n</diagnosis_contract>")[0]
        assert contract == SYSTEM_PROMPT
        assert "After the last check, output the JSON object and finish" in system
        assert "Return one entry in checks for every check_id" not in prompt
        assert 'return exactly {"concerns": []}' in prompt
        # All evidence is still present; changing the output task must not remove inputs.
        for evidence in packet.evidence:
            assert evidence.evidence_id in prompt
    if arm == "b4h":
        assert result["diagnosis"]["decomposition"]["review_prompt_version"] == (
            REVIEW_PROMPT_VERSION
        )


@pytest.mark.parametrize("payload", ['{}', '{"checks": [], "explanation": "done"}',
                                     '{"concerns": [], "checks": []}'])
def test_a_missing_or_wrong_review_cannot_silently_mean_no_concerns(payload):
    with pytest.raises(ValidationError):
        agent_base._parse_structured_json(payload, ChallengeSet)
    assert agent_base._parse_structured_json('{"concerns": []}', ChallengeSet).concerns == []


def test_the_budget_of_each_arm_is_measured_on_its_own_result(reference, case, provider):
    case_id, packet = case
    truth = diagnose_with_rules(packet)
    provider(truth)
    spent = {}
    for baseline, kwargs in (("r0", {}), ("b1", {}), ("b2", {"self_consistency_samples": 3}),
                             ("b3h", {}), ("x1", {})):
        result = run(baseline, packet, case_id, **kwargs)
        score = score_run(result, reference, case_id, f"{baseline}@notes")
        spent[baseline] = (score.llm_calls, score.output_tokens)
    assert spent["r0"] == (0, 0)
    assert spent["b1"] == (1, 5)
    assert spent["b2"] == (3, 15)  # three samples, five output tokens each
    assert spent["b3h"][0] == len(families(packet)) + 1
    assert spent["x1"][0] == 2  # one generation and one feedback that asked for nothing
    assert all(calls * 5 == tokens for calls, tokens in spent.values())


@pytest.mark.parametrize("baseline", ["r0", "x1"])
def test_a_v2_only_arm_refuses_a_v1_input_instead_of_running_something_else(baseline):
    from mafin.baselines.runner import require_schema_support
    from mafin.diagnosis import V1_INPUT_SCHEMA_VERSION

    with pytest.raises(ValueError, match="only under the v2 contract"):
        require_schema_support(baseline, V1_INPUT_SCHEMA_VERSION)
    require_schema_support("b1", V1_INPUT_SCHEMA_VERSION)


def test_a_v2_arm_records_only_the_roles_it_calls(case, provider):
    case_id, packet = case
    provider(diagnose_with_rules(packet))
    routes = {
        baseline: run(baseline, packet, case_id)["model_route"]["roles"]
        for baseline in ("b1", "x1", "b3h", "b4h")
    }
    assert routes["b1"] == {"single_llm": "m"}
    assert routes["x1"] == {"single_llm": "m", "self_feedback": "m", "self_revision": "m"}
    assert routes["b3h"] == {"family_analyst": "m", "moderator": "m"}
    assert routes["b4h"] == {"family_analyst": "m", "moderator": "m", "challenger": "m"}
    # The v1 personas never run under this contract, so no route may name them.
    assert not any(role in roles for roles in routes.values()
                   for role in ("technical", "sentiment", "bull", "bear"))


# --- M10 interventions -------------------------------------------------------


def test_restricting_evidence_keeps_what_a_family_needs_and_drops_the_rest(case):
    _, packet = case
    for family, check_ids in families(packet).items():
        view = restrict_packet(packet, family, check_ids)
        kept = {record.evidence_id for record in view.evidence}
        assert packet.scope.source_ref in kept
        plan = {item.check_id: item for item in packet.assessment_plan}
        for check_id in check_ids:
            item = plan[check_id]
            assert item.policy_ref is None or item.policy_ref in kept
            assert any(record.entity == item.entity for record in view.evidence) or (
                item.entity.startswith("sector-")
            )
        assert [item.check_id for item in view.assessment_plan] == check_ids
        assert kept <= {record.evidence_id for record in packet.evidence}
        if view.notes is not None:
            assert set(view.notes.texts) == kept  # the packet stays internally consistent
    # The case itself is untouched: the intervention restricts one agent's view.
    assert len(packet.evidence) >= max(
        len(restrict_packet(packet, family, ids).evidence)
        for family, ids in families(packet).items()
    )


def test_merged_roles_removes_the_roles_and_keeps_the_information(reference, case, provider):
    case_id, packet = case
    scripted = provider(diagnose_with_rules(packet))
    result = run("b3n", packet, case_id)
    decomposition = result["diagnosis"]["decomposition"]
    assert decomposition["ablation"] == "merged_roles"
    assert list(decomposition["families"]) == ["all_checks"]
    assert decomposition["families"]["all_checks"] == [
        item.check_id for item in packet.assessment_plan
    ]
    assert result["execution_summary"]["total_llm_calls"] == 2  # one analyst, one moderator
    analyst_prompt = next(p for p in scripted.prompts if "Your checks" in p)
    for record in packet.evidence:  # the same evidence as b3h, in the same presentation
        assert record.evidence_id in analyst_prompt
    assert score_run(result, reference, case_id, "b3n@notes").exact


def test_isolated_evidence_keeps_the_roles_and_narrows_each_view(case, provider):
    case_id, packet = case
    scripted = provider(diagnose_with_rules(packet))
    result = run("b3i", packet, case_id)
    decomposition = result["diagnosis"]["decomposition"]
    assert decomposition["ablation"] == "isolated_evidence"
    assert list(decomposition["families"]) == list(families(packet))
    seen = {family: set(report["evidence_seen"])
            for family, report in decomposition["analysts"].items()}
    assert all(view < {record.evidence_id for record in packet.evidence} for view in seen.values())
    narrow = min(seen, key=lambda family: len(seen[family]))
    prompt = next(p for p in scripted.prompts if f"({narrow})" in p)
    hidden = {record.evidence_id for record in packet.evidence} - seen[narrow]
    assert hidden and all(f'"{ref}"' not in prompt for ref in hidden)


def test_independent_samples_are_the_extra_inference_control_for_debate(case, provider):
    case_id, packet = case
    provider(diagnose_with_rules(packet))
    control = run("b3s", packet, case_id, self_consistency_samples=3)
    debate = run("b4h", packet, case_id)
    assert control["execution_summary"]["total_llm_calls"] == (
        debate["execution_summary"]["total_llm_calls"]
    )
    decomposition = control["diagnosis"]["decomposition"]
    assert decomposition["analyst_samples"] == 3 and decomposition["debate"] is False
    for report in decomposition["analysts"].values():
        assert report["aggregation"]["answers"] == ["sample-1", "sample-2", "sample-3"]
        assert "concerns" not in report  # no interaction, only more inference


@pytest.mark.parametrize("arm", ["b1", "b2", "b3s"])
def test_v2_sample_arms_use_point_two_in_the_actual_client(case, provider, arm):
    case_id, packet = case
    provider(diagnose_with_rules(packet))
    result = run(arm, packet, case_id, self_consistency_samples=3)
    assert result["attempts"]
    assert {attempt["effective_settings"]["temperature"]
            for attempt in result["attempts"]} == {0.2}
