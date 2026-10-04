"""Definições de métrica e cálculo por braço.

Cada métrica reportada tem uma entrada em `METRICS` com rótulo, unidade e uma
frase sobre o que ela **não** mostra. Rótulos de eixo e de coluna são gerados a
partir daqui: foi o descasamento entre uma legenda escrita à mão ("custo em
dólares") e o valor efetivamente plotado (um proxy de unidades de uso) que
produziu o defeito D5.

A concordância com a maioria dos sistemas avaliados não aparece aqui e não pode
ser reintroduzida sob outro nome (defeito D9): todos os sistemas participam da
construção dessa referência, então ela mede centralidade no painel, não acerto.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import mean
from typing import Any

from mafin.analysis.dataset import ExperimentData
from mafin.analysis.tariffs import TariffTable

CLASSIFICATIONS = ("estavel", "atencao", "risco_elevado", "desalinhada", "inconclusiva")
CLASSIFICATION_LABELS = {
    "estavel": "Estável",
    "atencao": "Atenção",
    "risco_elevado": "Risco elevado",
    "desalinhada": "Desalinhada",
    "inconclusiva": "Inconclusiva",
}

# Teto aplicado por `aggregate_self_consistency` a fatores positivos e negativos.
# Enquanto ele existir, a contagem de fatores é uma medida limitada por
# pós-processamento e não uma propriedade do modelo (defeito D6).
FACTOR_AGGREGATION_CAP = 20


class UnknownMetricError(KeyError):
    """Um artefato pediu uma métrica que não está no dicionário."""


@dataclass(frozen=True)
class MetricDef:
    key: str
    label: str
    unit: str
    precision: int = 2
    caveat: str = ""
    bounded_by_post_processing: bool = False
    caveat_in_caption: bool = False

    @property
    def axis_label(self) -> str:
        return f"{self.label} ({self.unit})" if self.unit else self.label

    def format(self, value: Any) -> str:
        if value is None:
            return "--"
        if isinstance(value, float):
            return f"{value:.{self.precision}f}"
        return str(value)


METRICS: dict[str, MetricDef] = {
    metric.key: metric
    for metric in (
        MetricDef(
            "cases", "Casos completos", "n", 0,
            "Casos com item de plano em todos os braços e repetições comparados.",
        ),
        MetricDef("planned_items", "Itens planejados", "n", 0,
                  "Caso x repetição planejados para o braço; denominador operacional."),
        MetricDef("completed_items", "Itens concluídos", "n", 0,
                  "Itens cuja última execução terminou sem erro operacional."),
        MetricDef("failed_items", "Itens com falha", "n", 0,
                  "Itens cuja última execução terminou em erro; não são abstenção financeira."),
        MetricDef("not_run_items", "Itens não executados", "n", 0,
                  "Planejados e ausentes, por exemplo após bloco interrompido."),
        MetricDef("reruns", "Reexecuções", "n", 0,
                  "Execuções completas repetidas de itens que falharam; não são repetições."),
        MetricDef(
            "conclusive_rate", "Conclusividade", "%", 1,
            "Não é qualidade: um inconclusivo por ausência de evidência é a resposta correta. "
            "Calculada só sobre saídas concluídas com classificação; ausências contam à parte.",
            caveat_in_caption=True,
        ),
        MetricDef("missing_outputs", "Saídas ausentes", "n", 0,
                  "Itens concluídos sem classificação legível; nunca contam como conclusivos."),
        MetricDef("calls_total", "Tentativas", "n", 0, "Inclui tentativas com erro e retries."),
        MetricDef("calls_ok", "Tentativas concluídas", "n", 0),
        MetricDef(
            "failed_attempts", "Tentativas com erro", "n", 0,
            "Erros do provedor e de parsing, inclusive em execuções que depois concluíram.",
        ),
        MetricDef(
            "failed_attempts_unmeasured_cost", "Tentativas com erro sem tokens", "n", 0,
            "Consumiram provedor e latência sem registrar tokens: custo desconhecido, não zero.",
        ),
        MetricDef(
            "tokens_per_planned_item", "Tokens por item", "tokens", 0,
            "Todas as tentativas, inclusive falhas; ausente se alguma tentativa não tem contagem.",
        ),
        MetricDef(
            "cost_usd_per_planned_item", "Custo por item", "USD", 4,
            "Estimativa contrafactual sobre tarifas públicas, incluindo tentativas falhas; não é "
            "o valor cobrado. Ausente quando alguma tentativa não tem tokens.",
        ),
        MetricDef(
            "latency_mean_seconds", "Latência média", "s", 1,
            "Tempo de ponta a ponta por item concluído, inclusive retries e backoff. Não é a "
            "soma das durações de nós; execuções sem medição ficam fora e são contadas.",
        ),
        MetricDef("latency_p50_seconds", "Latência P50", "s", 1),
        MetricDef("latency_p95_seconds", "Latência P95", "s", 1),
        MetricDef("latency_unmeasured", "Itens sem latência medida", "n", 0),
        MetricDef(
            "factors_avg", "Fatores por diagnóstico", "n", 1,
            f"Limitada a {FACTOR_AGGREGATION_CAP} pela agregação de self-consistency; "
            "um braço no teto está saturado, não mais detalhado.",
            bounded_by_post_processing=True, caveat_in_caption=True,
        ),
        MetricDef("factors_cap_rate", "Diagnósticos no teto de fatores", "%", 1,
                  "Fração de diagnósticos que atingiram o teto da agregação."),
        MetricDef(
            "ungrounded_mention_rate", "Menções infundadas", "%", 1,
            "Fração das menções verificadas sem correspondência heurística no snapshot completo. "
            "Não verifica entidade, unidade ou presença no prompt efetivo; pode errar nas duas "
            "direções. Comparações saem do denominador. Não mede qualidade financeira nem "
            "estabelece um piso de alucinação.",
            caveat_in_caption=True,
        ),
        MetricDef("ungrounded_ticker_count", "Tickers inexistentes citados", "n", 0,
                  "Códigos de negociação ausentes da carteira e dos dados externos recuperados."),
        MetricDef(
            "uncheckable_mention_rate", "Menções não verificáveis", "%", 1,
            "Afirmações comparativas e limites de intervalo, que uma consulta ao snapshot não "
            "decide. Reportadas para que o denominador da taxa anterior seja auditável.",
        ),
        MetricDef(
            "justification_words_avg", "Palavras na justificativa", "palavras", 1,
            "Descritiva. Inclui o prefixo de template da agregação de self-consistency "
            "enquanto o defeito D7 não for corrigido.",
            bounded_by_post_processing=True,
        ),
    )
}


def get_metric(key: str) -> MetricDef:
    try:
        return METRICS[key]
    except KeyError:
        raise UnknownMetricError(
            f"Métrica não declarada: {key!r}. Disponíveis: {', '.join(sorted(METRICS))}."
        ) from None


def percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def _diagnosis_output(row: dict[str, Any]) -> dict[str, Any]:
    return (row.get("diagnosis") or {}).get("output") or {}


def _known(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and value >= 0


def _ratio(numerator: float | None, denominator: int) -> float | None:
    return None if numerator is None or not denominator else numerator / denominator


def operational_metrics(data: ExperimentData, arm: str, tariffs: TariffTable) -> dict[str, Any]:
    """Resource and completion accounting over every plan item, run and attempt."""
    items = data.items_for(arm)
    executed = [data.runs[run_id] for item in items for run_id in item["run_ids"]
                if data.runs[run_id]["status"] != "not_run"]
    calls = data.calls_for(arm)
    failed_calls = [call for call in calls if call["status"] != "ok"]
    unmeasured = {id(call) for call in calls if not all(
        _known(call.get(key)) for key in ("input_tokens", "output_tokens")
    )}

    tokens_by_model: Counter[str] = Counter()
    calls_by_model: Counter[str] = Counter()
    cost_by_model: dict[str, float] = defaultdict(float)
    for call in calls:
        calls_by_model[call["model"]] += 1
        if id(call) in unmeasured:
            continue
        tokens_by_model[call["model"]] += call["input_tokens"] + call["output_tokens"]
        cost_by_model[call["model"]] += tariffs.cost_usd(
            call["model"], call["input_tokens"], call["output_tokens"]
        )
    complete_usage = not unmeasured
    tokens = float(sum(tokens_by_model.values())) if complete_usage else None
    cost = sum(cost_by_model.values()) if complete_usage else None

    completed = [data.final_run(item) for item in items if item["status"] == "ok"]
    latencies = [float(run["end_to_end_seconds"]) for run in completed
                 if _known(run.get("end_to_end_seconds"))]
    planned = len(items)
    return {
        "planned_items": planned,
        "completed_items": len(completed),
        "failed_items": sum(item["status"] == "error" for item in items),
        "not_run_items": sum(item["status"] == "not_run" for item in items),
        "reruns": sum(item["reruns"] for item in items),
        "runs_executed": len(executed),
        "calls_total": len(calls),
        "calls_ok": len(calls) - len(failed_calls),
        "failed_attempts": len(failed_calls),
        "failed_attempts_unmeasured_cost": sum(id(call) in unmeasured for call in failed_calls),
        "attempts_unmeasured_tokens": len(unmeasured),
        "tokens_observed_total": float(sum(tokens_by_model.values())),
        "tokens_total": tokens,
        "tokens_per_planned_item": _ratio(tokens, planned),
        "cost_usd_observed_lower_bound": sum(cost_by_model.values()),
        "cost_usd_total": cost,
        "cost_usd_per_planned_item": _ratio(cost, planned),
        "billed_cost_usd": None,
        "latency_mean_seconds": float(mean(latencies)) if latencies else None,
        "latency_p50_seconds": percentile(latencies, 0.50),
        "latency_p95_seconds": percentile(latencies, 0.95),
        "latency_unmeasured": len(completed) - len(latencies),
        "backoff_seconds_total": sum(
            float(call["backoff_seconds"]) for call in calls if _known(call.get("backoff_seconds"))
        ),
        "calls_by_model": dict(calls_by_model),
        "tokens_by_model": dict(tokens_by_model),
        "cost_usd_by_model": dict(cost_by_model),
    }


def compute_metrics(data: ExperimentData, tariffs: TariffTable) -> dict[str, Any]:
    tariffs.require_models(data.models())
    complete_cases = set(data.complete_case_ids)
    by_arm: dict[str, dict[str, Any]] = {}
    classifications: dict[str, dict[str, int]] = {}

    for arm in data.spec.arms:
        outputs = [
            _diagnosis_output(data.final_run(item)) for item in data.items_for(arm)
            if item["status"] == "ok" and item["case_id"] in complete_cases
        ]
        labeled = [output for output in outputs if output.get("classification")]
        labels = [output["classification"] for output in labeled]
        factor_counts = [
            len(output.get("positive_factors") or []) + len(output.get("negative_factors") or [])
            for output in labeled
        ]
        words = [len(str(output.get("justification") or "").split()) for output in labeled]
        by_arm[arm] = {
            "arm": arm,
            "label": data.spec.label(arm),
            "cases": len(complete_cases),
            **operational_metrics(data, arm, tariffs),
            "missing_outputs": len(outputs) - len(labeled),
            "conclusive_rate": _ratio(
                100.0 * sum(label != "inconclusiva" for label in labels), len(labels)
            ),
            "factors_avg": float(mean(factor_counts)) if factor_counts else None,
            "factors_cap_rate": _ratio(
                100.0 * sum(count >= FACTOR_AGGREGATION_CAP for count in factor_counts),
                len(factor_counts),
            ),
            "justification_words_avg": float(mean(words)) if words else None,
        }
        classifications[arm] = {
            label: sum(1 for value in labels if value == label) for label in CLASSIFICATIONS
        }

    return {
        "experiment": data.spec.name,
        "title": data.spec.title,
        "arms": list(data.spec.arms),
        "case_ids": data.complete_case_ids,
        "by_arm": by_arm,
        "classifications": classifications,
        "withdrawn_metrics": {
            "consensus_accuracy_proxy": (
                "Retirada. Media concordância com a classe majoritária dos próprios sistemas "
                "avaliados, que ajudam a construir a referência; mede centralidade no painel, "
                "não acerto. Uma referência sintética independente e avaliação humana cega "
                "estão propostas em M03/M08; ainda não foram executadas."
            )
        },
    }


def cost_ordering(metrics: dict[str, Any]) -> list[str]:
    """Braços com custo conhecido, do mais barato ao mais caro; desconhecidos ficam fora."""
    known = [arm for arm in metrics["by_arm"]
             if metrics["by_arm"][arm]["cost_usd_per_planned_item"] is not None]
    return sorted(known, key=lambda arm: (metrics["by_arm"][arm]["cost_usd_per_planned_item"], arm))
