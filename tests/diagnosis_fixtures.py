"""Shared v2 fixtures built from the M03 package. Labels are used only as mock answers."""

from __future__ import annotations

from pathlib import Path

from mafin.diagnosis.adapters import from_reference_input
from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.outputs import ModelDiagnosis
from mafin.research.reference import InputSet, ReferenceCase, ReferenceSet

REFERENCE = Path(__file__).resolve().parents[1] / "docs/research/reference"


def research_package() -> tuple[InputSet, ReferenceSet]:
    return (
        InputSet.model_validate_json((REFERENCE / "inputs.json").read_text()),
        ReferenceSet.model_validate_json((REFERENCE / "labels.json").read_text()),
    )


def v2_packets() -> dict[str, DiagnosisInput]:
    inputs, _ = research_package()
    return {case.case_id: from_reference_input(case) for case in inputs.cases}


def references() -> dict[str, ReferenceCase]:
    _, labels = research_package()
    return {case.case_id: case for case in labels.cases}


def reference_output(reference: ReferenceCase) -> ModelDiagnosis:
    """An authored answer shaped as model output, for mocked LLM responses only."""
    return ModelDiagnosis(
        observations=[
            {**observation.model_dump(), "evidence_refs": observation.evidence_refs}
            for observation in reference.observations
        ],
        checks=[
            {
                "check_id": check.check_id,
                "status": check.status,
                "observation_ids": check.observation_ids,
                "evidence_refs": check.support_sets[0],
                "gaps": [gap.model_dump() for gap in check.unresolved_requirements],
                "rationale": check.rationale,
            }
            for check in reference.checks
        ],
        explanation="Resposta autoral usada apenas como simulação de modelo em testes.",
    )
