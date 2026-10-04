"""Complete-condition reporting under the frozen M12 estimands; no inference."""

from __future__ import annotations

from typing import Any

from mafin.analysis.blocks import PlanItems
from mafin.analysis.inference import (
    condition_name,
    secondary_family,
)
from mafin.analysis.scoring import (
    Reference,
    ScoringError,
    convention_family,
    counterfactual_scores,
    drop_checks,
    paired_difference,
    repetition_stability,
    score_run,
    summarize,
)


def matrix_report(items: PlanItems, reference: Reference) -> dict[str, Any]:
    """Score every planned item, including missing outcomes, within its condition.

    The final-data caller must first close and audit the execution matrix. This
    pure reporting function is exercised with development fixtures before inference.
    """
    family = convention_family(reference)["conflict_agreed_resolution"]
    ignored = {f"{item['case_id']}/{item['check_id']}" for item in family}
    undetermined = {case_id for case_id, case in reference.cases.items()
                    if any(check["status"] == "undetermined" for check in case["checks"])}
    scores, conditions, corrected = {}, {}, {}
    for condition, group in sorted(items.items()):
        values, verified = [], []
        for planned, row in group.values():
            case_id = planned["case_id"]
            if case_id not in reference.cases:
                raise ScoringError(f"{condition}: case outside the reference split: {case_id}")
            values.append(score_run(row, reference, case_id, condition,
                                    planned["repetition_index"]))
            verified.append(score_run(row, reference, case_id, condition,
                                      planned["repetition_index"], record_key="corrected"))
        scores[condition], corrected[condition] = values, verified
        subset = [score for score in values if score.case_id in undetermined]
        conditions[condition] = {
            "summary": summarize(values),
            "without_convention_family": summarize(drop_checks(values, ignored)),
            "corrected_records": summarize(verified),
            "undetermined_reference_slice": summarize(subset) if subset else None,
            "counterfactuals": counterfactual_scores(values, reference),
            "repetition_stability": repetition_stability(values),
        }
    # A missing condition or plan item aborts the complete report, not just one p-value.
    secondary = secondary_family(scores)
    left, right = condition_name("b3h"), condition_name("b1")
    primary = paired_difference(scores[left], scores[right])
    sensitivity = {
        "without_citations": paired_difference(scores[left], scores[right],
                                                metric="exact_without_citations"),
        "without_convention_family": paired_difference(
            drop_checks(scores[left], ignored), drop_checks(scores[right], ignored),
        ),
        "corrected_records": paired_difference(corrected[left], corrected[right]),
    }
    # The shared k=1 point is relabeled only in the presentation, never resampled or rerun.
    budget_curve = [{"k": k, "condition": name,
                     "reuses_b1": k == 1, "summary": conditions[name]["summary"]}
                    for k, name in ((1, right), (2, condition_name("b2", 2)),
                                    (3, condition_name("b2", 3)))]
    descriptive = []
    for first, second in (
        (left, condition_name("b2", 2)), (left, condition_name("b2", 3)),
        (condition_name("b4h"), left),
        (condition_name("b3h", model="glm-5.3-flash"),
         condition_name("b1", model="glm-5.3-flash")),
        (condition_name("b3h", presentation="structured"),
         condition_name("b1", presentation="structured")),
    ):
        descriptive.append(paired_difference(scores[first], scores[second]))
    return {
        "version": "mafin-main-report/1", "release": reference.release,
        "split": reference.split, "conditions": conditions, "primary": primary,
        "secondary_family": secondary, "sensitivities": sensitivity,
        "descriptive_unadjusted_contrasts": descriptive, "budget_curve": budget_curve,
        "convention_family": family, "scope": "synthetic_constraint_and_evidence_reasoning",
        "financial_suitability_validated": False,
    }
