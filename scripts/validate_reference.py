"""Validate the M03 development reference package offline; not a model evaluator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from mafin.research.rederive import validate_rederivation
from mafin.research.reference import (
    AnnotationSet,
    CaseIndex,
    InputSet,
    ReferenceSet,
    validate_annotations,
    validate_case_index,
    validate_reference_set,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--directory", type=Path,
        default=Path(__file__).resolve().parents[1] / "docs/research/reference",
    )
    args = parser.parse_args()
    inputs = InputSet.model_validate_json((args.directory / "inputs.json").read_text())
    references = ReferenceSet.model_validate_json((args.directory / "labels.json").read_text())
    annotations = AnnotationSet.model_validate_json(
        (args.directory / "annotations.json").read_text()
    )
    validate_reference_set(inputs, references)
    rederived = validate_rederivation(inputs, references)
    validate_annotations(inputs, annotations)
    index = CaseIndex.model_validate_json((args.directory / "case-index.json").read_text())
    validate_case_index(index, references)
    for name, model in [
        ("inputs", InputSet), ("labels", ReferenceSet), ("annotations", AnnotationSet),
    ]:
        saved = json.loads((args.directory / f"{name}.schema.json").read_text())
        if saved != model.model_json_schema():
            raise ValueError(f"{name}.schema.json differs from its Pydantic format")
    print(f"Validated {len(inputs.cases)} input/reference pairs and three exported schemas.")
    print(f"Re-derived {rederived} check statuses, gaps, bounds and support sets from inputs.")
    print(f"Validated {len(index.counterfactual_pairs)} expected counterfactual relationships.")
    print(f"Human annotation records: {len(annotations.annotations)}.")
    print("Rule/integrity validation does not establish financial correctness or expert agreement.")


if __name__ == "__main__":
    main()
