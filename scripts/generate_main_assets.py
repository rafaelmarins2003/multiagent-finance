"""Generate M12 tables and manuscript values from the verified offline review."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def markdown_table(headers: list[str], rows: list[list]) -> str:
    return "\n".join("| " + " | ".join(map(str, row)) + " |"
                     for row in [headers, ["---"] * len(headers), *rows]) + "\n"


def generate(report: dict, diagnostics: dict) -> dict[str, str]:
    primary_model = "deepseek-v4.1-flash"
    order = [f"{arm}.k{k}.notes.{primary_model}" for arm, k in
             [("r0", 1), ("b1", 1), ("b2", 2), ("b2", 3), ("x1", 1), ("b3h", 1), ("b4h", 1)]]
    order += [f"{arm}.k1.structured.{primary_model}" for arm in ["b1", "b3h"]]
    order += [f"{arm}.k1.notes.glm-5.3-flash" for arm in ["b1", "b3h"]]
    if set(order) != set(report["conditions"]) or set(order) != set(diagnostics["conditions"]):
        raise ValueError("All eleven frozen conditions are required")
    rows, latex, errors, operations, secondary, counterfactuals = [], [], [], [], [], []
    gates, confusion, slices = [], [], []
    for name in order:
        c = report["conditions"][name]
        s, d = c["summary"], diagnostics["conditions"][name]
        b, op, e = s["budget"], s["operational"], s["errors"]
        if s["planned_items"] != 456 or sum(op.values()) != 456:
            raise ValueError("Every condition must retain its 456 planned items")
        arm, k, view, model = name.split(".", 3)
        label = {"b3h": "B3h", "b4h": "B4h"}.get(arm, arm.upper())
        label += f" ($k={k[1:]}$)" if arm == "b2" else ""
        model = "DS" if model == primary_model else "GLM"
        median = f"{b['output_tokens_median']:,.1f}"
        total = b["output_tokens_total"]
        rows.append([name, s["counts"]["exact"], f"{100*s['rates']['exact']:.2f}",
                     f"{100*s['rates']['exact_without_citations']:.2f}",
                     op["completed"], op["failed"], op["not_run"], b["llm_calls_total"],
                     median, b["output_tokens_unknown_items"],
                     total if total is not None else "unknown",
                     d["observed_output_tokens_lower_bound"]])
        latex.append(" & ".join([label, model, view, str(s["counts"]["exact"]),
                                  f"{100*s['rates']['exact']:.2f}",
                                  f"{100*s['rates']['exact_without_citations']:.2f}",
                                  median, str(b["llm_calls_total"]),
                                  f"{op['failed']}/{op['not_run']}"]) + r" \\")
        errors.append([name, s["planned_checks"], d["reference_violations"],
                       e["false_violations"], e["missed_violations"],
                       d["missed_violations_execution_omission"], e["unwarranted_decisions"],
                       e["unnecessary_abstentions"], e["incomplete_support"],
                       e["observation_errors"], e["observations_omitted"]])
        v, stability = s["verifier"], c["repetition_stability"]
        gates.append([name, *[s["counts"][f"gate_{g}"] for g in
                             ["valid", "states", "citations", "gaps", "observations", "summary"]]])
        for reference_state, predicted in s["confusion"].items():
            confusion.append([name, reference_state, *[predicted[state] for state in
                              ["met", "violated", "undetermined", "not_applicable", "missing"]]])
        subset = c["undetermined_reference_slice"]
        slices.append([name, subset["planned_items"], subset["counts"]["exact"],
                       f"{100*subset['rates']['exact']:.2f}"])
        operations.append([name, f"{d['seconds_mean']:.2f}", f"{b['seconds_median']:.2f}",
                           f"{d['seconds_p95_nearest_rank']:.2f}", stability["unstable_cases"],
                           v["caught"], v["missed"], v["false_alarm"],
                           v["without_verification"]])
        for intervention, counts in sorted(c["counterfactuals"]["by_intervention"].items()):
            counterfactuals.append([name, intervention,
                                    f"{counts['changed_ok']}/{counts['changed']}",
                                    f"{counts['invariant_ok']}/{counts['invariant']}",
                                    len(c["counterfactuals"]["unusable_pairs"])])
    for test in report["secondary_family"]["tests"]:
        interval = test["unadjusted_interval"]
        secondary.append([test["id"], test["left"], test["right"], test["metric"],
                          f"{100*test['difference']:+.2f}",
                          f"[{100*interval['ci_low']:.2f}, {100*interval['ci_high']:.2f}]",
                          f"{test['p_value']:.6f}", f"{test['holm_p_value']:.6f}"])
    headers = ["Condition", "Exact /456", "Exact %", "Without citations %", "OK", "Error",
               "Not run", "Calls", "Median output tokens (known items)", "Unknown token items",
               "Total output tokens", "Observed output tokens (lower bound)"]
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerows([headers, *rows])
    md = "# Main experiment: generated numerical supplement\n\n"
    md += ("Generated from the original frozen report and audited descriptive diagnostics. "
           "Every rate keeps the planned denominator. Token medians use only items with "
           "complete usage; unknown totals are not zero. DS denotes DeepSeek.\n\n")
    md += markdown_table(headers, rows)
    md += "\n## Check errors\n\nCounts overlap; execution omissions are not model abstentions.\n\n"
    md += markdown_table(["Condition", "Checks", "Reference violations", "False violations",
                          "Missed violations", "Missed from execution omission", "Unwarranted",
                          "Unnecessary abstention", "Incomplete support", "Observation errors",
                          "Observations omitted"], errors)
    md += "\n## Per-gate passes (out of 456)\n\n"
    md += markdown_table(["Condition", "Valid", "States", "Citations", "Gaps",
                          "Observations", "Summary"], gates)
    md += "\n## Reference-undetermined case slice\n\n"
    md += "Includes every planned item of cases with at least one undetermined reference check.\n\n"
    md += markdown_table(["Condition", "Planned items", "Exact", "Exact %"], slices)
    md += "\n## State confusion (columns are predicted states)\n\n"
    md += markdown_table(["Condition", "Reference state", "Met", "Violated", "Undetermined",
                          "Not applicable", "Missing"], confusion)
    md += "\n## Latency, repetition stability and verifier\n\n"
    md += ("Latency includes linked retries, excludes interblock waits; P95 uses nearest rank. "
           "Unstable cases are out of 152, and include operational failures. Verifier counts "
           "are relative to the author-defined endpoint, not financial truth.\n\n")
    md += markdown_table(["Condition", "Mean s", "Median s", "P95 s", "Unstable cases",
                          "Verifier caught", "Missed", "False alarms", "Unverified"], operations)
    md += "\n## Complete prespecified secondary family\n\n"
    md += "Intervals are unadjusted, descriptive 95% portfolio bootstrap intervals.\n\n"
    md += markdown_table(["ID", "Left", "Right", "Metric", "Difference pp", "95% CI pp",
                          "Raw p", "Holm p"], secondary)
    md += "\n## Counterfactuals\n\n"
    md += ("Counts concern output changes/invariance on valid pairs within each repetition, "
           "not correctness of the resulting states. Unusable pairs is the condition total "
           "(out of 342), repeated for context; do not sum it across interventions.\n\n")
    md += markdown_table(["Condition", "Intervention", "Changed / expected changes",
                          "Invariant / expected invariances", "Unusable pairs"], counterfactuals)
    table = (r"\begin{table*}[t]" + "\n" +
             r"\caption{All conditions, 456 planned items each. DS: DeepSeek; "
             r"GLM: robustness model. "
             r"Token medians use only items with complete usage. Calls include failed attempts "
             r"and linked resumes. E/NR denotes execution errors / unexecuted items.}" + "\n" +
             r"\label{tab:main-results}\centering\small" + "\n" +
             r"\begin{tabular}{lllrrrrrr}\toprule" + "\n" +
             r"Arm & Model & Input & Exact /456 & Exact (\%) & No citation gate (\%) "
             r"& Median tokens & Calls & E/NR \\\midrule" + "\n" +
             "\n".join(latex) + "\n" + r"\bottomrule\end{tabular}" + "\n" +
             r"\end{table*}" + "\n")
    macros = []
    for prefix, contrast in [("Primary", report["primary"]),
                             ("NoCitation", report["sensitivities"]["without_citations"]),
                             ("Debate", report["descriptive_unadjusted_contrasts"][2])]:
        for suffix, key in [("Effect", "difference"), ("Low", "ci_low"), ("High", "ci_high")]:
            macros.append("\\newcommand{\\" + prefix + suffix + "}{" +
                          f"{100*contrast[key]:.2f}" + "}")
    return {"conditions.csv": stream.getvalue(), "results.md": md,
            "results-table.tex": table, "values.tex": "\n".join(macros) + "\n"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--diagnostics", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report, diagnostics = (json.loads(p.read_text()) for p in [args.report, args.diagnostics])
    if sha(args.report) != diagnostics["provenance"]["original_report_sha256"]:
        raise ValueError("Diagnostics and original report do not match")
    assets = generate(report, diagnostics)
    manifest = {"report_sha256": sha(args.report), "diagnostics_sha256": sha(args.diagnostics),
                "generator_sha256": sha(Path(__file__)),
                "files": {name: hashlib.sha256(value.encode()).hexdigest()
                          for name, value in assets.items()}}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, value in assets.items():
        (args.output_dir / name).write_text(value)
    (args.output_dir / "provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Generated {len(assets)} assets and provenance in {args.output_dir}")


if __name__ == "__main__":
    main()
