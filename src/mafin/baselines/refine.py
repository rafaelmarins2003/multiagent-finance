"""Self-Refine as the external published comparator (M09, L09).

Madaan et al., *Self-Refine: Iterative Refinement with Self-Feedback*, NeurIPS 2023
([proceedings](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91edff07232fb1b55a505a9e9f6c0ff3-Abstract-Conference.html)).
No code of the authors is used or reproduced; this is our adaptation of the published
mechanism, implemented from the paper's description
([M02 matrix](../../../docs/research/literature-matrix.md), L09).

**Preserved.** One model plays all three parts with the same weights and settings:
it generates an answer, gives itself feedback on that answer, and revises it with the
feedback in context. Refinement repeats until the model stops asking for changes or
the declared round limit is reached, and every stage is charged to the budget.

**Adapted, and why.**

- The task definition and output schema are ours, shared with every arm (OD-02): the
  comparison is of the method, not of a task description.
- Feedback is a structured list of concerns with packet evidence IDs instead of free
  text. The contract requires traceable intermediate reports; free-text feedback
  could assert facts no record supports.
- Stopping is explicit: the model returns an empty concern list, which is the
  paper's "stop" signal made machine-readable. The round limit is declared before
  the run, not tuned per case.
- No gold feedback and no reference is available to any stage, in the paper's
  setting and in ours.

Both the initial and the final answers are kept in the result, so a refinement that
made the answer worse is visible rather than hidden by its last round.
"""

from __future__ import annotations

from typing import Any

from mafin.agents.base import Agent
from mafin.baselines.decomposition import ChallengeSet
from mafin.baselines.review import (
    REVIEW_OUTPUT,
    REVIEW_PROMPT_VERSION,
    render_review_packet,
    render_review_system,
)
from mafin.diagnosis import prompts as diagnosis_prompts
from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.outputs import ModelDiagnosis

REFINE_PROMPT_VERSION = "mafin-self-refine-prompt/en-2"
#: Declared before the run. Two rounds bound the budget; the model may stop earlier.
MAX_REFINE_ROUNDS = 2

FEEDBACK_ADDENDUM = """
You review your own answer to this packet. List only concerns you can ground in the
packet: a state its evidence does not support, a missing or wrong gap reason, a
missing citation, an observation that is not established, or a check you omitted.
Cite the evidence IDs behind each concern. An empty concerns list in the required
JSON object ends the revision.
"""

REVISION_ADDENDUM = """
You revise your own answer with your feedback in context. Correct what the packet
shows to be wrong and keep the rest. Return one entry for every check in the plan,
exactly once, with the observations they link to.
"""


class SelfFeedbackAgent(Agent):
    """The same model judging its own answer, with packet-grounded concerns."""

    role = "self_feedback"
    system_prompt = render_review_system(FEEDBACK_ADDENDUM)

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError("the refinement runner passes the packet and the answer")

    def run_diagnosis(
        self, packet: DiagnosisInput, presentation: str, answer: ModelDiagnosis,
    ) -> ChallengeSet:
        prompt = (
            f"{render_review_packet(packet, presentation)}\n\n"
            f"Your answer:\n{answer.model_dump_json(indent=2)}\n\n{REVIEW_OUTPUT}"
        )
        return self._invoke_structured(prompt, schema=ChallengeSet)


class SelfRevisionAgent(Agent):
    """The same model rewriting its answer under its own feedback."""

    role = "self_revision"
    system_prompt = diagnosis_prompts.SYSTEM_PROMPT + REVISION_ADDENDUM

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError("the refinement runner passes the packet, answer and feedback")

    def run_diagnosis(
        self, packet: DiagnosisInput, presentation: str, answer: ModelDiagnosis,
        feedback: ChallengeSet,
    ) -> ModelDiagnosis:
        prompt = (
            f"{diagnosis_prompts.render_user_prompt(packet, presentation)}\n\n"
            f"Your answer:\n{answer.model_dump_json(indent=2)}\n\n"
            f"Your feedback:\n{feedback.model_dump_json(indent=2)}"
        )
        return self._invoke_structured(prompt, schema=ModelDiagnosis)


def refinement_report(rounds: list[dict[str, Any]], stopped_by: str) -> dict[str, Any]:
    """What each round asked for and whether the answer changed."""
    return {
        "prompt_version": REFINE_PROMPT_VERSION,
        "review_prompt_version": REVIEW_PROMPT_VERSION,
        "max_rounds": MAX_REFINE_ROUNDS,
        "rounds_run": len(rounds),
        "stopped_by": stopped_by,
        "rounds": rounds,
    }


def round_record(
    index: int, feedback: ChallengeSet, before: ModelDiagnosis, after: ModelDiagnosis | None,
) -> dict[str, Any]:
    """One refinement round: its concerns and the checks whose state or gaps moved."""
    changed = []
    if after is not None:
        previous = {check.check_id: check for check in before.checks}
        for check in after.checks:
            source = previous.get(check.check_id)
            if source is None:
                changed.append({"check_id": check.check_id, "from": None, "to": check.status})
                continue
            gaps_before = sorted(gap.reason for gap in source.gaps)
            gaps_after = sorted(gap.reason for gap in check.gaps)
            if source.status != check.status or gaps_before != gaps_after:
                changed.append({
                    "check_id": check.check_id,
                    "from": f"{source.status}|{'+'.join(gaps_before)}",
                    "to": f"{check.status}|{'+'.join(gaps_after)}",
                })
    return {
        "round": index,
        "concerns": [concern.model_dump() for concern in feedback.concerns],
        "revised": after is not None,
        "changed_checks": changed,
    }
