"""Emissão de tabelas, figuras e proveniência.

Nada aqui é escrito à mão no manuscrito: rótulos de coluna, rótulos de eixo e
unidades vêm do dicionário de métricas, e cada artefato carrega a proveniência
das execuções que o produziram.
"""

from __future__ import annotations

import csv
import json
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mafin.analysis.dataset import ExperimentData
from mafin.analysis.metrics import CLASSIFICATION_LABELS, CLASSIFICATIONS, get_metric
from mafin.analysis.tariffs import TariffTable

LATEX_ESCAPES = {"&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#", "$": r"\$"}


@dataclass(frozen=True)
class TableSpec:
    key: str
    caption: str
    label: str
    metrics: list[str]
    include_tariff_note: bool = False


@dataclass(frozen=True)
class FigureSpec:
    key: str
    title: str
    metric: str
    caption: str
    label: str
    include_tariff_note: bool = False


TABLES: tuple[TableSpec, ...] = (
    TableSpec(
        key="operacional",
        caption="Métricas operacionais por modo de execução.",
        label="tab:operacional",
        metrics=[
            "planned_items",
            "completed_items",
            "failed_items",
            "reruns",
            "calls_total",
            "failed_attempts",
            "latency_mean_seconds",
            "latency_p50_seconds",
            "latency_p95_seconds",
            "tokens_per_planned_item",
        ],
    ),
    TableSpec(
        key="comparacao",
        caption="Conclusividade, detalhamento e custo por modo de execução.",
        label="tab:comparacao",
        metrics=[
            "conclusive_rate",
            "factors_avg",
            "factors_cap_rate",
            "justification_words_avg",
            "cost_usd_per_planned_item",
        ],
        include_tariff_note=True,
    ),
)

FIGURES: tuple[FigureSpec, ...] = (
    FigureSpec(
        key="cost_per_case",
        title="Custo estimado por caso",
        metric="cost_usd_per_planned_item",
        caption="Custo estimado por item planejado em cada modo de execução.",
        label="fig:custo",
        include_tariff_note=True,
    ),
    FigureSpec(
        key="conclusive_rate",
        title="Diagnósticos conclusivos",
        metric="conclusive_rate",
        caption=(
            "Taxa de diagnósticos conclusivos por modo de execução. Conclusividade não é "
            "acerto: ler junto com a distribuição de causas de inconclusão."
        ),
        label="fig:conclusividade",
    ),
)


@dataclass
class Emission:
    provenance: dict[str, Any]
    artifacts: list[Path] = field(default_factory=list)


def latex_escape(text: str) -> str:
    return "".join(LATEX_ESCAPES.get(char, char) for char in text)


def git_commit() -> dict[str, Any]:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
        )
        return {"commit": commit, "dirty": dirty}
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {"commit": None, "dirty": None}


def build_provenance(
    data: ExperimentData,
    tariffs: TariffTable,
    metrics: dict[str, Any],
) -> dict[str, Any]:
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "generator": "scripts/reproduce_paper.py",
        "git": git_commit(),
        "experiment": data.spec.name,
        "title": data.spec.title,
        "arms": list(data.spec.arms),
        "cases": len(data.case_ids),
        "case_ids": data.case_ids,
        "result_files": [str(path) for path in data.result_files],
        "trace_files": [str(path) for path in data.trace_files],
        "run_ids": sorted(
            run_id for run_id, run in data.runs.items() if run["status"] != "not_run"
        ),
        "plan_items": [
            {key: item[key] for key in ("case_id", "arm", "repetition_index", "run_ids",
                                         "final_run_id", "status", "reruns")}
            for item in data.plan_items.values()
        ],
        "manifest_ids": sorted({
            str(manifest.get("manifest_id")) for manifest in data.envelopes.values()
        }),
        "declared_variations": data.manifest_report.get("declared_variations", {}),
        "execution_deviations": data.deviations,
        "tariffs": tariffs.as_provenance(),
        "pre_manifest": data.spec.pre_manifest,
        "envelope_differences": data.envelope_differences,
        "envelope_mismatch_reason": data.spec.envelope_mismatch_reason,
        "inferred_legacy_replacements": data.superseded_runs,
        "incomplete_cases": data.incomplete_cases,
        "withdrawn_metrics": metrics["withdrawn_metrics"],
        "notes": data.spec.notes,
    }


def _provenance_lines(provenance: dict[str, Any], comment: str) -> list[str]:
    git = provenance["git"]
    lines = [
        f"{comment} gerado por {provenance['generator']} em {provenance['generated_at']}",
        f"{comment} experimento: {provenance['experiment']} "
        f"({provenance['cases']} casos, braços: {', '.join(provenance['arms'])})",
        f"{comment} commit: {git['commit']}"
        + (" (working tree sujo)" if git["dirty"] else ""),
        f"{comment} tarifas: {provenance['tariffs']['path']} "
        f"v{provenance['tariffs']['version']} cenário {provenance['tariffs']['scenario']}",
    ]
    if provenance["execution_deviations"]:
        lines.append(f"{comment} ATENÇÃO blocos com desvio: {provenance['execution_deviations']}")
    if provenance["envelope_differences"]:
        lines.append(
            f"{comment} ATENÇÃO envelope heterogêneo em "
            f"{', '.join(sorted(provenance['envelope_differences']))}: "
            f"{provenance['envelope_mismatch_reason']}"
        )
    return lines


def write_metric_table(
    spec: TableSpec,
    metrics: dict[str, Any],
    provenance: dict[str, Any],
    tariffs: TariffTable,
    *,
    output_dir: Path,
) -> list[Path]:
    definitions = [get_metric(key) for key in spec.metrics]
    header = ["Modo", *(definition.label for definition in definitions)]
    units = ["", *(definition.unit for definition in definitions)]
    rows = [
        [
            metrics["by_arm"][arm]["label"],
            *(
                definition.format(metrics["by_arm"][arm][definition.key])
                for definition in definitions
            ),
        ]
        for arm in metrics["arms"]
    ]

    csv_path = output_dir / f"{spec.key}.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        for line in _provenance_lines(provenance, "#"):
            handle.write(line + "\n")
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerow(units)
        writer.writerows(rows)

    caption = spec.caption
    if spec.include_tariff_note:
        caption = f"{caption} {tariffs.caption_note(set(_models_in(metrics)))}"
    # Só os avisos que mudam a leitura da tabela entram na legenda; o dicionário
    # de métricas guarda o resto e viaja no metrics.json.
    caveats = [
        f"{definition.label}: {definition.caveat}"
        for definition in definitions
        if definition.caveat_in_caption
    ]
    if caveats:
        caption = f"{caption} " + " ".join(caveats)

    column_spec = "@{}l" + "r" * len(definitions) + "@{}"
    tex_lines = [
        *_provenance_lines(provenance, "%"),
        r"\begin{table*}[!t]",
        r"\centering",
        rf"\caption{{{latex_escape(caption)}}}",
        rf"\label{{{spec.label}}}",
        rf"\begin{{tabular}}{{{column_spec}}}",
        r"\hline",
        " & ".join(
            latex_escape(f"{name} ({unit})" if unit else name)
            for name, unit in zip(header, units, strict=True)
        )
        + r" \\",
        r"\hline",
        *(" & ".join(latex_escape(cell) for cell in row) + r" \\" for row in rows),
        r"\hline",
        r"\end{tabular}",
        r"\end{table*}",
    ]
    tex_path = output_dir / f"{spec.key}.tex"
    tex_path.write_text("\n".join(tex_lines) + "\n", encoding="utf-8")
    return [csv_path, tex_path]


def write_classification_table(
    metrics: dict[str, Any],
    provenance: dict[str, Any],
    *,
    output_dir: Path,
) -> list[Path]:
    header = ["Modo", *(CLASSIFICATION_LABELS[label] for label in CLASSIFICATIONS)]
    rows = [
        [
            metrics["by_arm"][arm]["label"],
            *(str(metrics["classifications"][arm][label]) for label in CLASSIFICATIONS),
        ]
        for arm in metrics["arms"]
    ]

    csv_path = output_dir / "classificacoes.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        for line in _provenance_lines(provenance, "#"):
            handle.write(line + "\n")
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)

    tex_lines = [
        *_provenance_lines(provenance, "%"),
        r"\begin{table*}[!t]",
        r"\centering",
        r"\caption{Distribuição de classificações por modo de execução.}",
        r"\label{tab:classificacoes}",
        rf"\begin{{tabular}}{{@{{}}l{'r' * len(CLASSIFICATIONS)}@{{}}}}",
        r"\hline",
        " & ".join(latex_escape(name) for name in header) + r" \\",
        r"\hline",
        *(" & ".join(latex_escape(cell) for cell in row) + r" \\" for row in rows),
        r"\hline",
        r"\end{tabular}",
        r"\end{table*}",
    ]
    tex_path = output_dir / "classificacoes.tex"
    tex_path.write_text("\n".join(tex_lines) + "\n", encoding="utf-8")
    return [csv_path, tex_path]


def _models_in(metrics: dict[str, Any]) -> set[str]:
    models: set[str] = set()
    for arm in metrics["by_arm"].values():
        models.update(arm["calls_by_model"])
    return models


def write_figure(
    spec: FigureSpec,
    metrics: dict[str, Any],
    provenance: dict[str, Any],
    tariffs: TariffTable,
    *,
    output_dir: Path,
) -> list[Path]:
    definition = get_metric(spec.metric)
    values = {
        metrics["by_arm"][arm]["label"]: float(metrics["by_arm"][arm][definition.key])
        for arm in metrics["arms"] if metrics["by_arm"][arm][definition.key] is not None
    }
    unknown = [
        metrics["by_arm"][arm]["label"] for arm in metrics["arms"]
        if metrics["by_arm"][arm][definition.key] is None
    ]
    pdf_path = output_dir / f"{spec.key}.pdf"
    write_bar_chart_pdf(
        pdf_path,
        title=spec.title,
        axis_label=definition.axis_label,
        values=values,
        precision=definition.precision,
    )

    caption = spec.caption
    if unknown:
        caption = f"{caption} Valor desconhecido, omitido do gráfico: {', '.join(unknown)}."
    if spec.include_tariff_note:
        caption = f"{caption} {tariffs.caption_note(_models_in(metrics))}"
    if definition.caveat_in_caption:
        caption = f"{caption} {definition.caveat}"
    tex_lines = [
        *_provenance_lines(provenance, "%"),
        r"\begin{figure}[!t]",
        r"\centering",
        rf"\includegraphics[width=.9\columnwidth]{{figures/{spec.key}.pdf}}",
        rf"\caption{{{latex_escape(caption)}}}",
        rf"\label{{{spec.label}}}",
        r"\end{figure}",
    ]
    tex_path = output_dir / f"{spec.key}.tex"
    tex_path.write_text("\n".join(tex_lines) + "\n", encoding="utf-8")
    return [pdf_path, tex_path]


def _pdf_escape(text: str) -> str:
    return text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def write_bar_chart_pdf(
    path: Path,
    *,
    title: str,
    axis_label: str,
    values: dict[str, float],
    precision: int = 2,
) -> None:
    """Gráfico de barras horizontal, sem dependência externa.

    `axis_label` vem do dicionário de métricas: nenhuma legenda de eixo é
    escrita à mão em lugar nenhum do pipeline.
    """
    width, height = 540, 60 + 44 * max(len(values), 1)
    left, right, top = 110, 40, 56
    bar_height, gap = 24, 20
    max_value = max(values.values(), default=0.0) or 1.0

    commands = [
        f"1 1 1 rg 0 0 {width} {height} re f",
        "0 0 0 rg /F1 14 Tf",
        f"BT 32 {height - 28} Td ({_pdf_escape(title)}) Tj ET",
        "/F1 9 Tf",
        f"BT 32 18 Td ({_pdf_escape(axis_label)}) Tj ET",
    ]
    for index, (label, value) in enumerate(values.items()):
        y = height - top - index * (bar_height + gap)
        bar_width = (width - left - right) * (value / max_value)
        commands.extend(
            [
                "0 0 0 rg /F1 10 Tf",
                f"BT 32 {y + 7:.1f} Td ({_pdf_escape(label)}) Tj ET",
                "0.90 0.92 0.95 rg",
                f"{left} {y:.1f} {width - left - right} {bar_height} re f",
                "0.16 0.33 0.54 rg",
                f"{left} {y:.1f} {bar_width:.1f} {bar_height} re f",
                "0 0 0 rg /F1 9 Tf",
                f"BT {left + bar_width + 6:.1f} {y + 7:.1f} Td "
                f"({value:.{precision}f}) Tj ET",
            ]
        )

    stream = "\n".join(commands).encode("latin-1", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
            "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ).encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length "
        + str(len(stream)).encode("ascii")
        + b" >>\nstream\n"
        + stream
        + b"\nendstream",
    ]

    chunks = [b"%PDF-1.4\n"]
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(sum(len(chunk) for chunk in chunks))
        chunks.append(f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref = sum(len(chunk) for chunk in chunks)
    chunks.append(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    chunks.append(b"0000000000 65535 f \n")
    chunks.extend(f"{offset:010d} 00000 n \n".encode("ascii") for offset in offsets)
    chunks.append(
        (
            f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
        ).encode("ascii")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(chunks))


def emit_all(
    data: ExperimentData,
    metrics: dict[str, Any],
    tariffs: TariffTable,
    *,
    tables_dir: Path,
    figures_dir: Path,
    metrics_path: Path,
) -> Emission:
    provenance = build_provenance(data, tariffs, metrics)
    for directory in (tables_dir, figures_dir, metrics_path.parent):
        directory.mkdir(parents=True, exist_ok=True)

    artifacts: list[Path] = []
    for spec in TABLES:
        artifacts.extend(
            write_metric_table(spec, metrics, provenance, tariffs, output_dir=tables_dir)
        )
    artifacts.extend(write_classification_table(metrics, provenance, output_dir=tables_dir))
    for figure in FIGURES:
        artifacts.extend(write_figure(figure, metrics, provenance, tariffs, output_dir=figures_dir))

    payload = {"provenance": provenance, **metrics}
    metrics_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    artifacts.append(metrics_path)

    provenance_path = tables_dir / "provenance.json"
    provenance_path.write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    artifacts.append(provenance_path)

    return Emission(provenance=provenance, artifacts=artifacts)
