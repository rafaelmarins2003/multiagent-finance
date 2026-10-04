"""Reference-exact scoring of v2 diagnoses (M08).

The endpoint is the one fixed in the [scope decision](../../../docs/research/scope-decision.md):
a diagnosis is reference-exact when every gate below holds. The gates are scored
separately so that a failure is attributable, and the citation gate is also removed
as the prespecified sensitivity analysis, because support-set conventions are
author-defined.

| Gate | Meaning |
|---|---|
| `valid` | the record is structurally valid; an operational failure or a missing run fails it |
| `states` | every planned check appears once with the reference state |
| `citations` | every check cites a complete reference support set |
| `gaps` | undetermined checks carry the reference gap reasons; decided checks carry none |
| `observations` | every asserted observation matches a reference observation's identity
  and bounds |
| `summary` | the record's derived summary equals the reference summary |

Denominators are planned plan items and their planned checks, never completed runs:
a failed or unexecuted item scores zero on every gate and is also reported on its
own. Scoring never compares systems with each other, and no LLM judge is used.

Labels are joined by `input_sha256`, so a record scored against another release or a
mutated packet is refused instead of silently mismatched.
"""

from __future__ import annotations

import json
import math
import random
import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction
from itertools import product
from pathlib import Path
from typing import Any

from mafin.diagnosis.calculations import admissibility, measure
from mafin.diagnosis.inputs import PLAN_REF, CheckStatus, DiagnosisInput
from mafin.diagnosis.outputs import derive_summary
from mafin.diagnosis.rules import interval_status

STATUSES: tuple[CheckStatus, ...] = ("met", "violated", "undetermined", "not_applicable")
GATES = ("valid", "states", "citations", "gaps", "observations", "summary")
#: The endpoint without the author-defined citation convention (sensitivity analysis).
GATES_WITHOUT_CITATIONS = tuple(gate for gate in GATES if gate != "citations")
BUDGET_VERSION = "mafin-budget-accounting/3"
OBSERVATION_FIELDS = ("entity", "metric", "lower", "upper", "unit", "scope", "window")


class ScoringError(ValueError):
    """The scored runs and the reference do not describe the same cases."""


@dataclass(frozen=True)
class CheckScore:
    """One planned check of one run, compared with its reference check."""

    case_id: str
    check_id: str
    reference_status: CheckStatus
    status: CheckStatus | None
    reference_gaps: tuple[str, ...]
    gaps: tuple[str, ...]
    support: bool
    cited: tuple[str, ...]
    unknown_refs: tuple[str, ...]
    extra_refs: int
    minimal_support: int
    observation_match: bool
    observation_asserted: bool
    observation_omitted: bool
    reference_observation: bool

    @property
    def state_ok(self) -> bool:
        return self.status == self.reference_status

    @property
    def gaps_ok(self) -> bool:
        """Gate 4 compares the gap reasons themselves; a wrong state fails gate 2."""
        return self.gaps == self.reference_gaps

    @property
    def citations_ok(self) -> bool:
        return self.support and not self.unknown_refs

    @property
    def false_violation(self) -> bool:
        return self.status == "violated" and self.reference_status != "violated"

    @property
    def missed_violation(self) -> bool:
        return self.reference_status == "violated" and self.status != "violated"

    @property
    def unwarranted_decision(self) -> bool:
        """Decided a check the reference leaves undetermined."""
        return self.reference_status == "undetermined" and self.status in {"met", "violated"}

    @property
    def unnecessary_abstention(self) -> bool:
        return self.status == "undetermined" and self.reference_status in {"met", "violated"}

    @property
    def wrong_not_applicable(self) -> bool:
        return (self.status == "not_applicable") != (self.reference_status == "not_applicable")


@dataclass(frozen=True)
class CaseScore:
    """One plan item: its gates, its checks and why it did not run, if it did not."""

    case_id: str
    portfolio_id: str
    arm: str
    repetition: int | None
    outcome: str  # ok | error | not_run
    gates: dict[str, bool]
    checks: tuple[CheckScore, ...]
    findings: tuple[str, ...] = ()
    #: Budget actually spent by this plan item. `output_tokens` is None when any
    #: attempt reported no usage, so an unknown count never reads as zero (M07).
    llm_calls: int | None = None
    output_tokens: int | None = None
    length_stops: int = 0
    failed_attempts: int = 0
    #: End-to-end seconds of this plan item. Wall clock is a feasibility figure, not
    #: the controlled resource (C07): it mixes provider queueing with our own work.
    seconds: float | None = None
    #: M06 outcome for this record: passed, failed, unavailable, or None when no
    #: record exists. The verifier reads no labels, so this is a detector to be
    #: measured against the endpoint, never a correction of it.
    verification: str | None = None

    @property
    def exact(self) -> bool:
        return all(self.gates[gate] for gate in GATES)

    @property
    def exact_without_citations(self) -> bool:
        return all(self.gates[gate] for gate in GATES_WITHOUT_CITATIONS)


@dataclass
class Reference:
    """Development or pilot labels with the packets and case metadata they describe."""

    release: str
    split: str
    cases: dict[str, dict[str, Any]]
    packets: dict[str, DiagnosisInput]
    portfolios: dict[str, str]
    counterfactual_pairs: list[dict[str, Any]] = field(default_factory=list)

    def check(self, case_id: str, check_id: str) -> dict[str, Any]:
        return self.cases[case_id]["checks_by_id"][check_id]


def load_reference(directory: Path, split: str = "development") -> Reference:
    """Labels, packets and index of one split; the final split is never loaded here."""
    if split == "final":
        raise ScoringError(
            "the final split is scored only by the frozen M11/M12 protocol, not by this loader"
        )
    labels = json.loads((directory / f"labels-{split}.json").read_text(encoding="utf-8"))
    workload = json.loads((directory / f"workload-{split}.json").read_text(encoding="utf-8"))
    index = json.loads((directory / "index.json").read_text(encoding="utf-8"))
    packets = {
        case["case_id"]: DiagnosisInput.model_validate(case["diagnosis_input"])
        for case in workload["cases"]
    }
    cases = {}
    for case in labels["cases"]:
        checks = {check["check_id"]: check for check in case["checks"]}
        cases[case["case_id"]] = {**case, "checks_by_id": checks}
    portfolios = {
        case["case_id"]: case["portfolio_id"]
        for case in index["cases"] if case["case_id"] in cases
    }
    pairs = [
        pair for pair in index.get("counterfactual_pairs", [])
        if pair["base_case_id"] in cases and pair["variant_case_id"] in cases
    ]
    return Reference(
        release=labels["release"], split=labels["split"], cases=cases, packets=packets,
        portfolios=portfolios, counterfactual_pairs=pairs,
    )


def _observation_matches(asserted: dict[str, Any], reference: dict[str, Any]) -> bool:
    """Identity and bounds; decimal spellings are compared by value, not as text."""
    for field_name in OBSERVATION_FIELDS:
        left, right = asserted.get(field_name), reference.get(field_name)
        if field_name in {"lower", "upper"}:
            try:
                if left is None or Fraction(str(left)) != Fraction(str(right)):
                    return False
            except (ArithmeticError, ValueError):
                return False
        elif left != right:
            return False
    return True


def _check_score(
    case_id: str, check_id: str, reference: dict[str, Any],
    answer: dict[str, Any] | None, observations: dict[str, dict[str, Any]],
    packet_refs: set[str],
) -> CheckScore:
    reference_gaps = tuple(sorted(gap["reason"] for gap in reference["gaps"]))
    support_sets = [set(group) for group in reference["support_sets"]]
    minimal = min((len(group) for group in support_sets), default=0)
    reference_observation = reference.get("observation") is not None
    if answer is None:
        return CheckScore(
            case_id=case_id, check_id=check_id, reference_status=reference["status"], status=None,
            reference_gaps=reference_gaps, gaps=(), support=False, cited=(), unknown_refs=(),
            extra_refs=0, minimal_support=minimal, observation_match=False,
            observation_asserted=False, observation_omitted=bool(reference_observation),
            reference_observation=reference_observation,
        )
    cited = set(answer.get("evidence_refs") or [])
    covering = [group for group in support_sets if group <= cited]
    support = bool(covering)
    extra = len(cited - min(covering, key=len)) if covering else 0
    asserted = [observations[ref] for ref in answer.get("observation_ids") or []
                if ref in observations]
    observation_ok = not asserted or (reference_observation and all(
        _observation_matches(observation, reference["observation"]) for observation in asserted
    ))
    return CheckScore(
        case_id=case_id, check_id=check_id, reference_status=reference["status"],
        status=answer["status"], reference_gaps=reference_gaps,
        gaps=tuple(sorted(gap["reason"] for gap in answer.get("gaps") or [])),
        support=support, cited=tuple(sorted(cited)),
        unknown_refs=tuple(sorted(cited - packet_refs)),
        extra_refs=extra, minimal_support=minimal,
        observation_match=observation_ok, observation_asserted=bool(asserted),
        observation_omitted=bool(reference_observation) and not asserted,
        reference_observation=reference_observation,
    )


def score_run(
    row: dict[str, Any] | None, reference: Reference, case_id: str, arm: str,
    repetition: int | None = None, *, record_key: str = "output",
) -> CaseScore:
    """Gates and check scores of one plan item; `None` is an unexecuted run.

    `record_key` selects the raw model record (`output`) or the M06 corrected record
    (`corrected`), which are reported separately and never mixed.
    """
    case = reference.cases[case_id]
    packet = reference.packets[case_id]
    planned = [item.check_id for item in packet.assessment_plan]
    packet_refs = {evidence.evidence_id for evidence in packet.evidence} | {PLAN_REF}
    portfolio = reference.portfolios.get(case_id, "")
    history = (row or {}).get("_execution_history", [row] if row is not None else [])
    # A planned retry that never started does not erase earlier execution or its spend.
    outcome = "ok" if row is not None and row.get("status") == "ok" else (
        "error" if history else "not_run"
    )
    diagnosis = (row or {}).get("diagnosis") or {}
    if record_key == "corrected":
        record = ((diagnosis.get("verification") or {}).get("corrected_record")) or {}
    else:
        record = diagnosis.get("output") or {}
    if outcome == "ok" and record.get("input_sha256") not in {None, case["input_sha256"]}:
        raise ScoringError(
            f"{case_id}: the scored record was produced from another packet "
            f"({record.get('input_sha256')} is not the reference input digest)"
        )
    observations = {
        observation["observation_id"]: observation
        for observation in (record.get("output") or {}).get("observations", [])
    }
    answers = {check["check_id"]: check for check in (record.get("output") or {}).get("checks", [])}
    duplicates = Counter(
        check["check_id"] for check in (record.get("output") or {}).get("checks", [])
    )
    checks = tuple(
        _check_score(case_id, check_id, case["checks_by_id"][check_id],
                     answers.get(check_id) if duplicates[check_id] == 1 else None,
                     observations, packet_refs)
        for check_id in planned
    )
    valid = outcome == "ok" and record.get("validity") == "valid"
    linked = {ref for check_id in planned for ref in answers.get(check_id, {}).get(
        "observation_ids") or []}
    reference_observations = [
        check["observation"] for check in case["checks"] if check.get("observation")
    ]
    groundless_observations = sorted(
        observation_id for observation_id in set(observations) - linked
        if not any(_observation_matches(observations[observation_id], counterpart)
                   for counterpart in reference_observations)
    )
    summary = record.get("summary") if valid else None
    derived = derive_summary(
        [answers[check_id]["status"] for check_id in planned if check_id in answers]
    ).model_dump() if valid and len(answers) == len(planned) else None
    gates = {
        "valid": valid,
        "states": valid and all(check.state_ok for check in checks),
        "citations": valid and all(check.citations_ok for check in checks),
        "gaps": valid and all(check.gaps_ok for check in checks),
        "observations": valid and all(check.observation_match for check in checks)
        and not groundless_observations,
        "summary": bool(valid and summary == derived and summary == case["summary"]),
    }
    findings = tuple(sorted({finding["code"] for finding in record.get("findings") or []}))
    def sum_known(values: list[int | float | None]) -> int | float | None:
        return sum(values) if all(value is not None for value in values) else None

    operations = [item.get("operational") or {} for item in history]
    return CaseScore(
        case_id=case_id, portfolio_id=portfolio, arm=arm, repetition=repetition,
        outcome=outcome, gates=gates, checks=checks, findings=findings,
        llm_calls=sum_known([
            (item.get("execution_summary") or {}).get("total_llm_calls") for item in history
        ]) if history else None,
        output_tokens=sum_known([
            ((operation.get("tokens") or {}).get("output_tokens") or {}).get("total")
            for operation in operations
        ]) if history else None,
        length_stops=sum(
            (attempt.get("response_metadata") or {}).get("done_reason") == "length"
            for item in history for attempt in item.get("attempts", [])
        ),
        failed_attempts=sum(operation.get("failed_attempts", 0) for operation in operations),
        seconds=(sum_known([item.get("end_to_end_seconds") for item in history])
                 if history else None),
        verification=(diagnosis.get("verification") or {}).get("outcome"),
    )


def confusion(scores: list[CaseScore]) -> dict[str, dict[str, int]]:
    """Reference state against answered state; `missing` covers absent answers."""
    matrix = {
        reference: {answer: 0 for answer in (*STATUSES, "missing")} for reference in STATUSES
    }
    for score in scores:
        for check in score.checks:
            matrix[check.reference_status][check.status or "missing"] += 1
    return matrix


def verifier_detection(scores: list[CaseScore], *, metric: str = "exact") -> dict[str, Any]:
    """Does the packet-bound verifier flag the answers the endpoint rejects?

    The verifier (M06) reads the packet and the record, never the labels, so this is
    a selective-prediction question, not a correction: how often a failed
    verification coincides with an answer that is not reference-exact. A caught item
    is one the verifier flagged and the endpoint rejects; a missed item is one it
    passed and the endpoint rejects; a false alarm is one it flagged and the endpoint
    accepts. Items without a record are excluded and counted.
    """
    counts = {"caught": 0, "missed": 0, "false_alarm": 0, "agreed_pass": 0}
    unavailable = 0
    for score in scores:
        if score.verification not in {"passed", "failed"}:
            unavailable += 1
            continue
        exact = bool(getattr(score, metric))
        flagged = score.verification == "failed"
        if flagged and not exact:
            counts["caught"] += 1
        elif flagged and exact:
            counts["false_alarm"] += 1
        elif exact:
            counts["agreed_pass"] += 1
        else:
            counts["missed"] += 1
    judged = sum(counts.values())
    rejected = counts["caught"] + counts["missed"]
    flagged = counts["caught"] + counts["false_alarm"]
    return {
        "metric": metric,
        "records_judged": judged,
        "without_verification": unavailable,
        **counts,
        "detection_rate": counts["caught"] / rejected if rejected else None,
        "flag_precision": counts["caught"] / flagged if flagged else None,
    }


def budget(scores: list[CaseScore]) -> dict[str, Any]:
    """Calls and generated tokens actually spent, so quality is read next to its cost.

    A total is `None` when any executed item reported an unknown token count: an
    unknown budget is not a zero budget. Items that never ran contribute nothing to
    the totals and are visible in the operational counts instead.
    """
    executed = [score for score in scores if score.outcome != "not_run"]
    calls = [score.llm_calls for score in executed if score.llm_calls is not None]
    tokens = [score.output_tokens for score in executed]
    known = [value for value in tokens if value is not None]
    seconds = [score.seconds for score in executed if score.seconds is not None]
    return {
        "version": BUDGET_VERSION,
        "population": "all_executed_including_failures",
        "rerun_accounting": "all_linked_executions; latest_outcome_only",
        "seconds_policy": "sum_execution_durations_excluding_interblock_waits",
        "items_measured": len(executed),
        "failed_items_measured": sum(score.outcome == "error" for score in executed),
        "seconds_median": statistics.median(seconds) if seconds else None,
        "seconds_total": sum(seconds) if len(seconds) == len(executed) else None,
        "llm_calls_total": sum(calls) if len(calls) == len(executed) else None,
        "llm_calls_median": statistics.median(calls) if calls else None,
        "output_tokens_total": sum(known) if len(known) == len(tokens) else None,
        "output_tokens_median": statistics.median(known) if known else None,
        "output_tokens_unknown_items": len(tokens) - len(known),
        "length_stops": sum(score.length_stops for score in scores),
        "failed_attempts": sum(score.failed_attempts for score in scores),
    }


def summarize(scores: list[CaseScore]) -> dict[str, Any]:
    """Rates over planned items and planned checks, with their numerators."""
    items = len(scores)
    checks = [check for score in scores for check in score.checks]
    if not items:
        raise ScoringError("no plan items to summarize")
    answered = [check for check in checks if check.status is not None]
    counts = {
        "exact": sum(score.exact for score in scores),
        "exact_without_citations": sum(score.exact_without_citations for score in scores),
        **{f"gate_{gate}": sum(score.gates[gate] for score in scores) for gate in GATES},
    }
    check_counts = {
        "check_state": sum(check.state_ok for check in checks),
        "check_gaps": sum(check.gaps_ok for check in checks),
        "check_support": sum(check.support for check in checks),
        "check_citations": sum(check.citations_ok for check in checks),
        "check_observations": sum(check.observation_match for check in checks),
    }
    errors = {
        "false_violations": sum(check.false_violation for check in checks),
        "missed_violations": sum(check.missed_violation for check in checks),
        "unwarranted_decisions": sum(check.unwarranted_decision for check in checks),
        "unnecessary_abstentions": sum(check.unnecessary_abstention for check in checks),
        "wrong_not_applicable": sum(check.wrong_not_applicable for check in checks),
        "gap_reason_errors": sum(check.state_ok and not check.gaps_ok for check in checks),
        "unknown_citations": sum(bool(check.unknown_refs) for check in checks),
        "incomplete_support": sum(not check.support for check in answered),
        "observation_errors": sum(not check.observation_match for check in answered),
        "observations_omitted": sum(check.observation_omitted for check in answered),
    }
    cited_extra = [check.extra_refs for check in answered if check.support]
    return {
        "arm": scores[0].arm if scores else "",
        "planned_items": items,
        "planned_checks": len(checks),
        "operational": {
            "completed": sum(score.outcome == "ok" for score in scores),
            "failed": sum(score.outcome == "error" for score in scores),
            "not_run": sum(score.outcome == "not_run" for score in scores),
        },
        "counts": counts,
        "rates": {key: value / items for key, value in counts.items()},
        "check_counts": check_counts,
        "check_rates": {key: value / len(checks) for key, value in check_counts.items()},
        "errors": errors,
        "citation_precision": {
            "checks_with_complete_support": len(cited_extra),
            "extra_refs_total": sum(cited_extra),
            "extra_refs_per_check": sum(cited_extra) / len(cited_extra) if cited_extra else None,
        },
        "budget": budget(scores),
        "verifier": verifier_detection(scores),
        "confusion": confusion(scores),
        "structural_findings": dict(sorted(Counter(
            code for score in scores for code in score.findings
        ).items())),
    }


def case_metric(scores: list[CaseScore], metric: str = "exact") -> dict[str, tuple[str, float]]:
    """Per case: its portfolio and the metric averaged over repetitions of one arm."""
    if metric not in {"exact", "exact_without_citations"}:
        raise ScoringError(f"unknown case metric {metric!r}")
    values: dict[str, list[float]] = {}
    portfolios: dict[str, str] = {}
    for score in scores:
        values.setdefault(score.case_id, []).append(float(getattr(score, metric)))
        portfolios[score.case_id] = score.portfolio_id or score.case_id
    return {case: (portfolios[case], sum(v) / len(v)) for case, v in values.items()}


def paired_difference(
    left: list[CaseScore], right: list[CaseScore], *, metric: str = "exact",
    resamples: int = 10_000, seed: int = 20260915, level: float = 0.95,
) -> dict[str, Any]:
    """Paired difference (left - right) with a cluster bootstrap over portfolios.

    The portfolio is the resampling unit because its cases are variants of one
    scenario: profile variants, repeated calls and multiple checks are not
    independent portfolios. Repetitions of a case are averaged before pairing. Only
    cases present in both arms are compared, and the excluded ones are reported
    instead of dropped silently.
    """
    first, second = case_metric(left, metric), case_metric(right, metric)
    shared = sorted(set(first) & set(second))
    if not shared:
        raise ScoringError("the two arms share no case")
    clusters: dict[str, list[float]] = {}
    for case_id in shared:
        clusters.setdefault(first[case_id][0], []).append(first[case_id][1] - second[case_id][1])
    units = list(clusters.values())
    observed = sum(sum(values) for values in units) / len(shared)
    rng = random.Random(seed)
    draws = []
    for _ in range(resamples):
        sample = [units[rng.randrange(len(units))] for _ in units]
        size = sum(len(values) for values in sample)
        draws.append(sum(sum(values) for values in sample) / size)
    draws.sort()
    tail = (1 - level) / 2
    low = draws[max(0, int(tail * resamples) - 1)]
    high = draws[min(resamples - 1, int((1 - tail) * resamples))]
    return {
        "metric": metric,
        "left": left[0].arm if left else "",
        "right": right[0].arm if right else "",
        "cases": len(shared),
        "portfolios": len(units),
        "difference": observed,
        "ci_level": level,
        "ci_low": low,
        "ci_high": high,
        "resamples": resamples,
        "seed": seed,
        "excluded_cases": sorted((set(first) | set(second)) - set(shared)),
    }


#: Two-sided normal quantile at 95%. The projection below is a planning figure, not
#: an inference from the pilot, so no small-sample t correction is claimed for it.
_Z95 = 1.959964


def _cluster_means(
    left: list[CaseScore], right: list[CaseScore] | None, metric: str,
) -> tuple[list[float], list[int], list[str]]:
    """Per-portfolio mean of the metric (or of the paired difference) and its case count."""
    first = case_metric(left, metric)
    if right is None:
        shared, second = sorted(first), None
    else:
        second = case_metric(right, metric)
        shared = sorted(set(first) & set(second))
    if not shared:
        raise ScoringError("no case to group by portfolio")
    clusters: dict[str, list[float]] = {}
    for case_id in shared:
        value = first[case_id][1] if second is None else first[case_id][1] - second[case_id][1]
        clusters.setdefault(first[case_id][0], []).append(value)
    portfolios = sorted(clusters)
    means = [sum(clusters[name]) / len(clusters[name]) for name in portfolios]
    return means, [len(clusters[name]) for name in portfolios], portfolios


def rate_interval(
    scores: list[CaseScore], *, metric: str = "exact", resamples: int = 10_000,
    seed: int = 20260915, level: float = 0.95,
) -> dict[str, Any]:
    """One arm's rate with a cluster bootstrap over portfolios.

    The same resampling unit as the paired contrast, so a single-arm rate and a
    difference are read with comparable uncertainty. Failed and unexecuted items are
    already zeros in their case scores, so the denominator stays the planned items.
    """
    means, sizes, _ = _cluster_means(scores, None, metric)
    total = sum(sizes)
    observed = sum(mean * size for mean, size in zip(means, sizes, strict=True)) / total
    rng = random.Random(seed)
    draws = []
    for _ in range(resamples):
        picked = [rng.randrange(len(means)) for _ in means]
        weight = sum(sizes[index] for index in picked)
        draws.append(sum(means[index] * sizes[index] for index in picked) / weight)
    draws.sort()
    tail = (1 - level) / 2
    low = draws[max(0, int(tail * resamples) - 1)]
    high = draws[min(resamples - 1, int((1 - tail) * resamples))]
    return {
        "arm": scores[0].arm if scores else "",
        "metric": metric,
        "cases": total,
        "portfolios": len(means),
        "rate": observed,
        "ci_level": level,
        "ci_low": low,
        "ci_high": high,
        "half_width": (high - low) / 2,
        "resamples": resamples,
        "seed": seed,
    }


def repetition_stability(
    scores: list[CaseScore], *, metric: str = "exact",
) -> dict[str, Any]:
    """How often repetitions of the same case disagree on the endpoint, within one arm.

    Repetitions measure within-arm variability; they are not additional independent
    portfolios ([analysis plan](../../../docs/research/analysis-plan.md)). A case whose
    repetitions disagree is reported as unstable, and the mean pairwise disagreement
    is the figure that sizes how many repetitions the main run needs.
    """
    values: dict[str, list[float]] = {}
    for score in scores:
        values.setdefault(score.case_id, []).append(float(getattr(score, metric)))
    repeated = {case: outcomes for case, outcomes in values.items() if len(outcomes) > 1}
    disagreements = []
    for outcomes in repeated.values():
        pairs = [(a, b) for index, a in enumerate(outcomes) for b in outcomes[index + 1:]]
        disagreements.append(sum(a != b for a, b in pairs) / len(pairs))
    tokens = [score.output_tokens for score in scores
              if score.outcome == "ok" and score.output_tokens is not None]
    return {
        "arm": scores[0].arm if scores else "",
        "metric": metric,
        "cases_with_repetitions": len(repeated),
        "repetitions_per_case": sorted({len(outcomes) for outcomes in repeated.values()}),
        "unstable_cases": sum(min(outcomes) != max(outcomes) for outcomes in repeated.values()),
        "mean_pairwise_disagreement": (
            sum(disagreements) / len(disagreements) if disagreements else None
        ),
        "output_tokens_spread": (
            statistics.stdev(tokens) / statistics.mean(tokens)
            if len(tokens) > 1 and statistics.mean(tokens) else None
        ),
    }


def precision_projection(
    left: list[CaseScore], right: list[CaseScore] | None = None, *, metric: str = "exact",
    portfolio_counts: Sequence[int] = (21, 26, 38), margins: Sequence[float] = (0.05, 0.10),
    resamples: int = 10_000, seed: int = 20260915, level: float = 0.95,
) -> dict[str, Any]:
    """Half-width a larger run would have, from the spread the pilot actually shows.

    The pilot estimates the between-portfolio standard deviation of the quantity
    (an arm's rate, or the paired difference when `right` is given); the half-width
    at `n` portfolios is then `z * sd / sqrt(n)`. This assumes portfolios of similar
    size, which the benchmark satisfies, and it is a **planning** figure: the pilot's
    own `sd` is uncertain, so `conservative` repeats the projection with the upper
    bound of a bootstrap interval for `sd`, and both are reported.

    It answers a design question, not an experimental one. It cannot make a small
    pilot informative about the effect, and no result is read from it.
    """
    means, sizes, portfolios = _cluster_means(left, right, metric)
    if len(means) < 3:
        raise ScoringError("projecting precision needs at least three portfolios")
    total = sum(sizes)
    observed = sum(mean * size for mean, size in zip(means, sizes, strict=True)) / total
    sd = statistics.stdev(means)
    rng = random.Random(seed)
    spreads = []
    for _ in range(resamples):
        picked = [means[rng.randrange(len(means))] for _ in means]
        spreads.append(statistics.stdev(picked) if min(picked) != max(picked) else 0.0)
    spreads.sort()
    sd_upper = spreads[min(resamples - 1, int(level * resamples))]
    projection = [
        {
            "portfolios": count,
            "half_width": _Z95 * sd / math.sqrt(count),
            "half_width_conservative": _Z95 * sd_upper / math.sqrt(count),
        }
        for count in portfolio_counts
    ]
    needed = [
        {
            "margin": margin,
            "portfolios": math.ceil((_Z95 * sd / margin) ** 2) if sd else 0,
            "portfolios_conservative": (
                math.ceil((_Z95 * sd_upper / margin) ** 2) if sd_upper else 0
            ),
        }
        for margin in margins
    ]
    return {
        "metric": metric,
        "quantity": "paired_difference" if right is not None else "rate",
        "left": left[0].arm if left else "",
        "right": (right[0].arm if right else None) if right is not None else None,
        "pilot_portfolios": len(means),
        "pilot_cases": total,
        "observed": observed,
        "between_portfolio_sd": sd,
        "between_portfolio_sd_upper": sd_upper,
        "projection": projection,
        "portfolios_for_margin": needed,
        "resamples": resamples,
        "seed": seed,
    }


def counterfactual_scores(scores: list[CaseScore], reference: Reference) -> dict[str, Any]:
    """Pair cases within their repetition; never overwrite or cross-pair repetitions."""
    groups: dict[int | None, list[CaseScore]] = {}
    identities = set()
    for score in scores:
        identity = (score.case_id, score.repetition)
        if identity in identities:
            raise ScoringError(f"duplicate counterfactual case/repetition: {identity}")
        identities.add(identity)
        groups.setdefault(score.repetition, []).append(score)
    reports = {
        str(repetition): _counterfactual_repetition(group, reference)
        for repetition, group in groups.items()
    }
    counts = (
        "pairs", "changed_checks", "changed_as_expected", "invariant_checks", "invariance_held",
    )
    by_intervention: dict[str, dict[str, int]] = {}
    for report in reports.values():
        for name, bucket in report["by_intervention"].items():
            merged = by_intervention.setdefault(name, dict.fromkeys(bucket, 0))
            for key, value in bucket.items():
                merged[key] += value
    return {
        "version": "mafin-counterfactual-summary/2",
        "arm": scores[0].arm if scores else "",
        "pairing_unit": "case_pair_within_repetition",
        **{key: sum(report[key] for report in reports.values()) for key in counts},
        "unusable_pairs": [f"rep={rep}:{pair}" for rep, report in reports.items()
                           for pair in report["unusable_pairs"]],
        "by_intervention": by_intervention,
        "by_repetition": reports,
    }


def _counterfactual_repetition(scores: list[CaseScore], reference: Reference) -> dict[str, Any]:
    """Expected changes and invariances of one arm, measured on its own answers.

    A pair counts only when both cases ran in this arm and both records are valid,
    because a missing state is not an invariance. Unusable pairs are reported.
    """
    states = {
        score.case_id: {check.check_id: check.status for check in score.checks}
        for score in scores if score.gates["valid"]
    }
    changed_ok = changed_total = invariant_ok = invariant_total = 0
    unusable: list[str] = []
    by_intervention: dict[str, dict[str, int]] = {}
    for pair in reference.counterfactual_pairs:
        base, variant = pair["base_case_id"], pair["variant_case_id"]
        if base not in states or variant not in states:
            unusable.append(f"{base}->{variant}")
            continue
        bucket = by_intervention.setdefault(
            pair["intervention"], {"changed_ok": 0, "changed": 0, "invariant_ok": 0, "invariant": 0}
        )
        for check_id in pair["changed_check_ids"]:
            changed_total += 1
            bucket["changed"] += 1
            if states[base].get(check_id) != states[variant].get(check_id):
                changed_ok += 1
                bucket["changed_ok"] += 1
        for check_id in pair["invariant_check_ids"]:
            invariant_total += 1
            bucket["invariant"] += 1
            if states[base].get(check_id) == states[variant].get(check_id) is not None:
                invariant_ok += 1
                bucket["invariant_ok"] += 1
    return {
        "arm": scores[0].arm if scores else "",
        "pairs": len(reference.counterfactual_pairs) - len(unusable),
        "unusable_pairs": unusable,
        "changed_checks": changed_total,
        "changed_as_expected": changed_ok,
        "invariant_checks": invariant_total,
        "invariance_held": invariant_ok,
        "by_intervention": by_intervention,
    }


def drop_checks(scores: list[CaseScore], ignored: set[str]) -> list[CaseScore]:
    """The same scores without the named `case_id/check_id` checks, gates recomputed.

    Used for prespecified sensitivity analyses, such as excluding the convention
    family below. The `valid` and `summary` gates are properties of the whole record
    and are kept as scored.
    """
    trimmed = []
    for score in scores:
        checks = tuple(
            check for check in score.checks
            if f"{check.case_id}/{check.check_id}" not in ignored
        )
        gates = dict(score.gates)
        valid = gates["valid"]
        gates["states"] = valid and all(check.state_ok for check in checks)
        gates["citations"] = valid and all(check.citations_ok for check in checks)
        gates["gaps"] = valid and all(check.gaps_ok for check in checks)
        gates["observations"] = gates["observations"] or (
            valid and all(check.observation_match for check in checks)
        )
        trimmed.append(replace(score, gates=gates, checks=checks))
    return trimmed


def convention_family(reference: Reference) -> dict[str, list[dict[str, str]]]:
    """Checks whose label rests on a convention an arm may defensibly read otherwise.

    One family is known (model review, prompt `en-1`): an unresolved source conflict
    that every admissible resolution would decide the same way. The rubric leaves the
    check undetermined because the conflict is unresolved; an arm may answer the state
    that every resolution shares. The rubric stays frozen and M08 reports this family
    separately instead of folding it into the error counts.

    Membership is computed, not listed: for each check the reference leaves
    undetermined with `conflicting_sources`, the packet is re-measured once per
    combination of conflicting records, and the check joins the family when every
    combination decides it the same way.
    """
    members = []
    for case_id, case in sorted(reference.cases.items()):
        packet = reference.packets[case_id]
        plan = {item.check_id: item for item in packet.assessment_plan}
        for check in case["checks"]:
            if check["status"] != "undetermined":
                continue
            if not any(gap["reason"] == "conflicting_sources" for gap in check["gaps"]):
                continue
            item = plan[check["check_id"]]
            if item.metric == "funding_assignment":
                continue  # a non-numeric rule; no interval to agree on
            decided = set()
            for variant in _resolutions(packet, item):
                value = measure(variant, item)
                if value.lower is None or value.upper is None:
                    decided.add("undetermined")
                else:
                    decided.add(interval_status(value.lower, value.upper, item))
            if len(decided) == 1 and decided <= {"met", "violated"}:
                members.append({
                    "case_id": case_id, "check_id": check["check_id"],
                    "agreed_status": decided.pop(),
                })
    return {"conflict_agreed_resolution": members}


def _resolutions(packet: DiagnosisInput, item: Any) -> list[DiagnosisInput]:
    """One packet per combination of the conflicting admissible records it holds."""
    groups = []
    for entity, metric in sorted({(record.entity, record.metric) for record in packet.evidence}):
        records = [record for record in packet.records(metric, entity)
                   if not admissibility(packet, item, record)]
        if len(records) > 1 and len({record.value for record in records}) > 1:
            groups.append(records)
    if not groups:
        return []
    conflicting = {record.evidence_id for group in groups for record in group}
    variants = []
    for combination in product(*groups):
        kept = conflicting - {record.evidence_id for record in combination}
        variants.append(packet.model_copy(update={
            "evidence": [e for e in packet.evidence if e.evidence_id not in kept],
        }))
    return variants
