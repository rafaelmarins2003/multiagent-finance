"""Versioned v2 diagnosis contract: inputs, model outputs, records and adapters."""

from mafin.diagnosis.inputs import INPUT_SCHEMA_VERSION, DiagnosisInput, input_digest
from mafin.diagnosis.outputs import (
    OUTPUT_SCHEMA_VERSION,
    RECORD_SCHEMA_VERSION,
    V1_INPUT_SCHEMA_VERSION,
    V1_OUTPUT_SCHEMA_VERSION,
    DiagnosisRecord,
    ModelDiagnosis,
    build_record,
    derive_summary,
)

__all__ = [
    "INPUT_SCHEMA_VERSION",
    "OUTPUT_SCHEMA_VERSION",
    "RECORD_SCHEMA_VERSION",
    "V1_INPUT_SCHEMA_VERSION",
    "V1_OUTPUT_SCHEMA_VERSION",
    "DiagnosisInput",
    "DiagnosisRecord",
    "ModelDiagnosis",
    "build_record",
    "derive_summary",
    "input_digest",
]
