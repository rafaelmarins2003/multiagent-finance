"""Constraint-wise aggregation of several v2 answers (M09).

Used by the self-consistency arm and by the decomposition arms. Aggregation is
**per check**, never over a whole diagnosis: a case-level vote would let one check's
majority overwrite another check's evidence.

Two rules keep the aggregate honest:

1. The winning answer of a check is one an individual answer actually produced,
   with its own gaps, citations and observation. Nothing is synthesized: an
   aggregate `undetermined` that no answer gave would need a gap reason nobody
   stated.
2. A tie is resolved by the earliest answer, deterministically, and recorded as a
   tie. Voting never erases a breach that admissible evidence establishes: the
   deterministic control decides that question, and the vote table below shows
   exactly which answers disagreed.

The vote table is part of the result, so a reader can see the disagreement instead
of only its resolution.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.outputs import CheckOutput, ModelDiagnosis, ObservationOutput

AGGREGATION_VERSION = "mafin-constraint-vote/1"

EXPLANATION = (
    "Constraint-wise aggregation {version} over {answers} answers, on {total} checks: "
    "unanimous on {unanimous}, decided by plurality on {plurality}, and decided by the "
    "earliest answer after a tie on {ties}. Each check keeps the gaps, citations and "
    "observation of the answer it came from."
)


def _key(check: CheckOutput) -> tuple[str, tuple[str, ...]]:
    return check.status, tuple(sorted(gap.reason for gap in check.gaps))


def aggregate_constraint_wise(
    packet: DiagnosisInput, answers: list[ModelDiagnosis], *, labels: list[str] | None = None,
) -> tuple[ModelDiagnosis, dict[str, Any]]:
    """The per-check plurality answer, with the vote table behind it.

    `labels` name the sources (sample indices, agent roles) in the vote table; they
    default to positional labels. A check no answer emitted exactly once is left out,
    which makes the record invalid, as it should: the arm did not answer it.
    """
    if not answers:
        raise ValueError("aggregation needs at least one answer")
    names = labels or [f"answer-{index + 1}" for index in range(len(answers))]
    if len(names) != len(answers):
        raise ValueError("every answer needs one label")

    checks: list[CheckOutput] = []
    observations: list[ObservationOutput] = []
    votes: dict[str, Any] = {}
    unanimous = plurality = ties = 0
    for item in packet.assessment_plan:
        emitted = []
        for index, answer in enumerate(answers):
            matching = [check for check in answer.checks if check.check_id == item.check_id]
            if len(matching) == 1:
                emitted.append((index, matching[0]))
        if not emitted:
            votes[item.check_id] = {"votes": {}, "winner": None, "tie": False, "source": None}
            continue
        counts = Counter(_key(check) for _, check in emitted)
        top = max(counts.values())
        winners = [key for key, count in counts.items() if count == top]
        index, check = next((i, c) for i, c in emitted if _key(c) in winners)
        if len(winners) > 1:
            ties += 1
        elif top == len(emitted):
            unanimous += 1
        else:
            plurality += 1

        links = []
        for observation_id in check.observation_ids:
            source = next(
                (o for o in answers[index].observations if o.observation_id == observation_id),
                None,
            )
            if source is None:
                links.append(observation_id)  # stays unresolved; the record records it
                continue
            renamed = f"{names[index]}:{observation_id}"
            if all(existing.observation_id != renamed for existing in observations):
                observations.append(source.model_copy(update={"observation_id": renamed}))
            links.append(renamed)
        checks.append(check.model_copy(update={"observation_ids": links}))
        votes[item.check_id] = {
            "votes": {f"{status}|{'+'.join(gaps)}": count for (status, gaps), count in
                      sorted(counts.items())},
            "winner": f"{check.status}|{'+'.join(sorted(gap.reason for gap in check.gaps))}",
            "tie": len(winners) > 1,
            "source": names[index],
        }

    aggregate = ModelDiagnosis(
        observations=observations,
        checks=checks,
        explanation=EXPLANATION.format(
            version=AGGREGATION_VERSION, answers=len(answers), unanimous=unanimous,
            total=len(packet.assessment_plan), plurality=plurality, ties=ties,
        ),
    )
    table = {
        "aggregation_version": AGGREGATION_VERSION,
        "answers": names,
        "unanimous_checks": unanimous,
        "plurality_checks": plurality,
        "tie_checks": ties,
        "checks": votes,
    }
    return aggregate, table
