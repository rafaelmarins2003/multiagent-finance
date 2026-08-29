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
        MetricDef("cases", "Casos", "n", 0, "Casos presentes em todos os braços comparados."),
        MetricDef(
            "conclusive_rate",
            "Conclusividade",
            "%",
            1,
            "Não é qualidade: um inconclusivo por ausência de evidência é a resposta correta. "
            "Reportar sempre com a distribuição de causas.",
            caveat_in_caption=True,
        ),
        MetricDef("calls_total", "Chamadas", "n", 0, "Inclui tentativas com erro."),
        MetricDef("calls_ok", "Chamadas concluídas", "n", 0),
        MetricDef(
            "failed_attempts",
            "Tentativas com erro",
            "n",
            0,
            "Erros transitórios do provedor e falhas de parsing, antes da resposta válida.",
        ),
        MetricDef(
            "failed_attempts_unmeasured_cost",
            "Tentativas com erro sem tokens",
            "n",
            0,
            "Consumiram provedor e latência, mas não registraram tokens: o custo delas é "
            "desconhecido, não zero.",
        ),
        MetricDef("tokens_per_case", "Tokens por caso", "tokens", 0),
        MetricDef(
            "cost_usd_per_case",
            "Custo por caso",
            "USD",
            4,
            "Estimativa contrafactual sobre tarifas públicas; não é o valor pago ao provedor "
            "de execução. Cobre apenas chamadas com tokens registrados.",
        ),
        MetricDef(
            "latency_mean_seconds",
            "Latência média",
            "s",
            1,
            "Soma das latências de nó por caso. Sob concorrência maior que 1 não equivale a "
            "tempo de parede, e inclui o backoff de retentativa.",
        ),
        MetricDef("latency_p50_seconds", "Latência P50", "s", 1),
        MetricDef("latency_p95_seconds", "Latência P95", "s", 1),
        MetricDef(
            "factors_avg",
            "Fatores por diagnóstico",
            "n",
            1,
            f"Limitada a {FACTOR_AGGREGATION_CAP} pela agregação de self-consistency; "
            "um braço no teto está saturado, não mais detalhado.",
            bounded_by_post_processing=True,
            caveat_in_caption=True,
        ),
        MetricDef(
            "factors_cap_rate",
            "Diagnósticos no teto de fatores",
            "%",
            1,
            "Fração de diagnósticos que atingiram o teto da agregação.",
        ),
        MetricDef(
            "ungrounded_mention_rate",
            "Menções infundadas",
            "%",
            1,
            "Fração das menções verificáveis que não constam do snapshot que o agente recebeu. "
            "Medida conservadora: conversões de unidade e agregações óbvias contam como "
            "ancoradas, e afirmações comparativas saem do denominador. É um piso da taxa de "
            "alucinação, não uma estimativa central.",
            caveat_in_caption=True,
        ),
        MetricDef(
            "ungrounded_ticker_count",
            "Tickers inexistentes citados",
            "n",
            0,
            "Códigos de negociação ausentes da carteira e dos dados externos recuperados.",
        ),
        MetricDef(
            "uncheckable_mention_rate",
            "Menções não verificáveis",
            "%",
            1,
            "Afirmações comparativas e limites de intervalo, que uma consulta ao snapshot não "
            "decide. Reportadas para que o denominador da taxa anterior seja auditável.",
        ),
        MetricDef(
            "justification_words_avg",
            "Palavras na justificativa",
            "palavras",
            1,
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


def percentile(values: list[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def _diagnosis_output(row: dict[str, Any]) -> dict[str, Any]:
    return (row.get("diagnosis") or {}).get("output") or {}


def compute_metrics(data: ExperimentData, tariffs: TariffTable) -> dict[str, Any]:
    tariffs.require_models(data.models())

    by_arm: dict[str, dict[str, Any]] = {}
    classifications: dict[str, dict[str, int]] = {}

    for arm in data.spec.arms:
        rows = [arms[arm] for arms in data.diagnoses.values() if arm in arms]
        calls = data.calls_for(arm)
        ok_calls = [call for call in calls if call["status"] == "ok"]
        failed_calls = [call for call in calls if call["status"] != "ok"]

        labels = [_diagnosis_output(row).get("classification") for row in rows]
        factor_counts = [
            len(_diagnosis_output(row).get("positive_factors") or [])
            + len(_diagnosis_output(row).get("negative_factors") or [])
            for row in rows
        ]
        words = [
            len(str(_diagnosis_output(row).get("justification") or "").split()) for row in rows
        ]
        latencies = [
            float((row.get("execution_summary") or {}).get("total_node_latency_seconds") or 0.0)
            for row in rows
        ]

        tokens_by_model: Counter[str] = Counter()
        calls_by_model: Counter[str] = Counter()
        cost_by_model: dict[str, float] = defaultdict(float)
        cost_total = 0.0
        for call in ok_calls:
            model = call["model"]
            input_tokens = call["input_tokens"] or 0
            output_tokens = call["output_tokens"] or 0
            calls_by_model[model] += 1
            tokens_by_model[model] += input_tokens + output_tokens
            cost = tariffs.cost_usd(model, input_tokens, output_tokens)
            cost_by_model[model] += cost
            cost_total += cost

        case_count = len(rows) or 1
        by_arm[arm] = {
            "arm": arm,
            "label": data.spec.label(arm),
            "cases": len(rows),
            "conclusive_rate": 100.0
            * sum(label != "inconclusiva" for label in labels)
            / case_count,
            "calls_total": len(calls),
            "calls_ok": len(ok_calls),
            "failed_attempts": len(failed_calls),
            "failed_attempts_unmeasured_cost": sum(
                call["total_tokens"] is None for call in failed_calls
            ),
            "tokens_per_case": float(sum(tokens_by_model.values())) / case_count,
            "cost_usd_total": cost_total,
            "cost_usd_per_case": cost_total / case_count,
            "latency_mean_seconds": float(mean(latencies)) if latencies else 0.0,
            "latency_p50_seconds": float(percentile(latencies, 0.50)),
            "latency_p95_seconds": float(percentile(latencies, 0.95)),
            "factors_avg": float(mean(factor_counts)) if factor_counts else 0.0,
            "factors_cap_rate": 100.0
            * sum(count >= FACTOR_AGGREGATION_CAP for count in factor_counts)
            / case_count,
            "justification_words_avg": float(mean(words)) if words else 0.0,
            "calls_by_model": dict(calls_by_model),
            "tokens_by_model": dict(tokens_by_model),
            "cost_usd_by_model": dict(cost_by_model),
        }
        classifications[arm] = {
            label: sum(1 for value in labels if value == label) for label in CLASSIFICATIONS
        }

    return {
        "experiment": data.spec.name,
        "title": data.spec.title,
        "arms": list(data.spec.arms),
        "case_ids": data.case_ids,
        "by_arm": by_arm,
        "classifications": classifications,
        "withdrawn_metrics": {
            "consensus_accuracy_proxy": (
                "Retirada. Media concordância com a classe majoritária dos próprios sistemas "
                "avaliados, que ajudam a construir a referência; mede centralidade no painel, "
                "não acerto. Substituída pela suíte sintética e pela avaliação humana cega."
            )
        },
    }


def cost_ordering(metrics: dict[str, Any]) -> list[str]:
    """Braços ordenados do mais barato ao mais caro, para análise de sensibilidade."""
    return sorted(
        metrics["by_arm"],
        key=lambda arm: (metrics["by_arm"][arm]["cost_usd_per_case"], arm),
    )
