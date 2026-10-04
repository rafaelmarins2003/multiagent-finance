"""Correspondência heurística de números e tickers contra um snapshot.

O índice cobre o snapshot inteiro, embora agentes recebam visões compactadas.
O verificador não vincula a afirmação à entidade, ao campo, à unidade ou à
janela corretos. Conversões e agregações aceitas também podem criar coincidências;
cálculos legítimos não cobertos podem ser classificados como infundados.
Portanto, a taxa pode errar nas duas direções e não é um piso de alucinação nem
uma avaliação independente de qualidade financeira.

Traces atuais guardam texto do prompt sujeito a truncamento; traces antigos
podem conter somente hashes. Este módulo não usa esse texto para limitar o
índice à evidência efetivamente apresentada. O caminho v2 usa o verificador de
afirmações estruturadas em mafin.diagnosis.verification; este índice legado recusa
pacotes e snapshots v2 para impedir seu uso como métrica de qualidade nova.
"""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Literal

TICKER_RE = re.compile(r"\b[A-Z]{4}\d{1,2}\b")
NUMBER_RE = re.compile(r"(?<![\w,.])\d[\d.,]*")
MAX_DECIMALS = 4
CONTEXT_RADIUS = 45
MAX_SUBSET_SIZE = 5
MAX_HOLDINGS_FOR_SUBSETS = 20
# "entre 27% e 81%": o segundo limite de um intervalo também é comparativo.
RANGE_TAIL_RE = re.compile(r"entre\b[^.;]{0,40}\se\s*(?:R\$\s*)?$", re.IGNORECASE)

# Uma afirmação comparativa não diz que um valor existe, diz que algo está de um
# lado de um limiar. Uma consulta ao snapshot não decide isso, então essas
# menções saem do denominador em vez de contarem como infundadas.
COMPARATIVE_RE = re.compile(
    r"(?:[<>]=?|≥|≤|acima de|abaixo de|superior a|inferior a|maior que|menor que|"
    r"até|mais de|menos de|entre|a partir de)\s*(?:R\$\s*)?$",
    re.IGNORECASE,
)

MentionKind = Literal["ticker", "number"]
Status = Literal["grounded", "derived", "ungrounded", "uncheckable"]


@dataclass(frozen=True)
class Mention:
    kind: MentionKind
    raw: str
    context: str
    candidates: tuple[float, ...] = ()
    decimals: int = 0
    comparative: bool = False


@dataclass(frozen=True)
class Verdict:
    mention: Mention
    status: Status
    evidence: str


def _decimals_of(text: str) -> int:
    cleaned = text.strip().rstrip(".,")
    if "," in cleaned:
        return len(cleaned.rsplit(",", 1)[1])
    if "." in cleaned:
        tail = cleaned.rsplit(".", 1)[1]
        # Um grupo de exatamente três dígitos é ambíguo entre milhar e decimal;
        # `number_candidates` devolve as duas leituras.
        return 0 if len(tail) == 3 else len(tail)
    return 0


def number_candidates(raw: str) -> tuple[float, ...]:
    """Leituras plausíveis de um número em texto pt-BR ou en-US.

    Devolve todas as interpretações razoáveis. Se qualquer uma delas casar com o
    snapshot, a menção é considerada ancorada: preferimos não acusar o sistema
    por causa de separador decimal.
    """
    cleaned = raw.strip().rstrip(".,")
    if not cleaned or not any(char.isdigit() for char in cleaned):
        return ()

    readings: list[str] = []
    if "," in cleaned and "." in cleaned:
        readings.append(cleaned.replace(".", "").replace(",", "."))
    elif "," in cleaned:
        readings.append(cleaned.replace(",", "."))
        readings.append(cleaned.replace(",", ""))
    elif "." in cleaned:
        readings.append(cleaned)
        readings.append(cleaned.replace(".", ""))
    else:
        readings.append(cleaned)

    values = []
    for reading in readings:
        try:
            value = float(reading)
        except ValueError:
            continue
        if value not in values:
            values.append(value)
    return tuple(values)


def extract_mentions(text: str) -> list[Mention]:
    mentions: list[Mention] = []
    for match in TICKER_RE.finditer(text):
        mentions.append(
            Mention(kind="ticker", raw=match.group(), context=_context(text, match.span()))
        )
    for match in NUMBER_RE.finditer(text):
        raw = match.group()
        candidates = number_candidates(raw)
        if not candidates:
            continue
        mentions.append(
            Mention(
                kind="number",
                raw=raw,
                context=_context(text, match.span()),
                candidates=candidates,
                decimals=_decimals_of(raw),
                comparative=bool(
                    COMPARATIVE_RE.search(text[: match.start()])
                    or RANGE_TAIL_RE.search(text[: match.start()])
                ),
            )
        )
    return mentions


def _context(text: str, span: tuple[int, int]) -> str:
    start = max(0, span[0] - CONTEXT_RADIUS)
    end = min(len(text), span[1] + CONTEXT_RADIUS)
    return " ".join(text[start:end].split())


def _has_numeric_field(values: dict[str, Any]) -> bool:
    return any(
        isinstance(item, int | float) and not isinstance(item, bool)
        for key, item in values.items()
        if key not in {"data_gaps"}
    )


def collect_strings(value: Any) -> list[str]:
    """Todo texto livre de uma estrutura aninhada, em ordem estável."""
    found: list[str] = []
    if isinstance(value, str):
        found.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            found.extend(collect_strings(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(collect_strings(item))
    return found


class SnapshotIndex:
    """Valores e tickers que o snapshot torna disponíveis, com sua origem."""

    def __init__(self, snapshot: dict[str, Any]):
        if snapshot.get("diagnosis_input") is not None or snapshot.get("schema_version") == (
            "mafin-diagnosis-input/2"
        ):
            raise ValueError("v2 evidence requires mafin.diagnosis.verification, not SnapshotIndex")
        self.portfolio_tickers: set[str] = set()
        self.mentioned_tickers: set[str] = set()
        self._raw_values: list[tuple[float, str]] = []
        self._derived_values: list[tuple[float, str]] = []
        self._index_tree(snapshot, path="")
        self._index_tickers(snapshot)
        self._index_derived(snapshot)
        self._index_unit_conversions()
        self.values = sorted(self._raw_values)
        self.derived = sorted(self._derived_values)

    def _record(self, value: float, path: str) -> None:
        self._raw_values.append((value, path))

    def _record_derived(self, value: float, label: str) -> None:
        self._derived_values.append((value, label))

    @staticmethod
    def _lookup(
        table: list[tuple[float, str]],
        candidate: float,
        decimals: int,
    ) -> str | None:
        """Qualquer valor que produza a menção por arredondamento ou truncamento.

        Casar chaves arredondadas falha de duas formas observadas nos dados:
        o texto arredonda 28,985 para 28,99 enquanto o Python arredonda para
        28,98, e o texto trunca 4,8973 em "4,89" em vez de arredondar para 4,90.
        A janela cobre as duas convenções e nada além delas — sua largura
        continua sendo a precisão que a própria menção declarou.
        """
        # Arredondar admite meio passo para cada lado; truncar admite um passo
        # inteiro, mas só na direção que se afasta de zero. Alargar os dois lados
        # absolveria quase tudo: o conjunto derivado é denso em inteiros.
        step = 10.0**-decimals
        below = 0.5 * step if candidate >= 0 else step
        above = step if candidate >= 0 else 0.5 * step
        low = bisect_left(table, (candidate - below - 1e-12, ""))
        high = bisect_right(table, (candidate + above + 1e-12, chr(0x10FFFF)))
        return table[low][1] if low < high else None

    def _index_tree(self, node: Any, path: str) -> None:
        if isinstance(node, bool):
            return
        if isinstance(node, int | float):
            self._record(float(node), path or "raiz")
            return
        if isinstance(node, str):
            for match in NUMBER_RE.finditer(node):
                for candidate in number_candidates(match.group()):
                    self._record(candidate, path or "raiz")
            return
        if isinstance(node, dict):
            for key, item in node.items():
                self._index_tree(item, f"{path}.{key}" if path else str(key))
        elif isinstance(node, list):
            for index, item in enumerate(node):
                self._index_tree(item, f"{path}[{index}]")

    def _index_tickers(self, snapshot: dict[str, Any]) -> None:
        for holding in snapshot.get("portfolio", []):
            ticker = str(holding.get("ticker", "")).strip().upper()
            if ticker:
                self.portfolio_tickers.add(ticker)
        for text in collect_strings(snapshot):
            self.mentioned_tickers.update(TICKER_RE.findall(text))
        for key in ("market_data", "fundamental_data", "sentiment_data"):
            section = snapshot.get(key) or {}
            if isinstance(section, dict):
                self.mentioned_tickers.update(
                    str(name).strip().upper() for name in section if isinstance(name, str)
                )

    def _index_derived(self, snapshot: dict[str, Any]) -> None:
        """Agregações que um analista enuncia sem que ninguém as tenha escrito."""
        portfolio = snapshot.get("portfolio") or []
        weights: dict[str, float] = defaultdict(float)
        total = 0.0
        for holding in portfolio:
            try:
                weight = float(holding.get("weight", 0.0))
            except (TypeError, ValueError):
                continue
            total += weight
            sector = str(holding.get("sector") or "sem setor")
            weights[sector] += weight
            self._record_derived(weight * 100, "peso da posição em pontos percentuais")

        self._record_derived(total, "soma dos pesos")
        self._record_derived(total * 100, "soma dos pesos em pontos percentuais")
        self._record_derived(float(len(portfolio)), "número de posições")
        self._record_derived(float(len(weights)), "número de setores")
        for sector, weight in weights.items():
            self._record_derived(weight, f"peso do setor {sector}")
            self._record_derived(weight * 100, f"peso do setor {sector} em pontos percentuais")

        # Grupos de setores: "55,5% em Energia Elétrica e Financeiro".
        sector_items = list(weights.items())
        for size in range(2, min(4, len(sector_items)) + 1):
            for group in combinations(sector_items, size):
                total_weight = sum(weight for _, weight in group)
                label = "soma dos setores " + ", ".join(name for name, _ in group)
                self._record_derived(total_weight, label)
                self._record_derived(total_weight * 100, f"{label} em pontos percentuais")

        self._index_subset_weights(portfolio)
        self._index_weighted_averages(snapshot, portfolio)
        self._index_coverage(snapshot, portfolio)

    def _index_subset_weights(self, portfolio: list[dict[str, Any]]) -> None:
        """Somas de grupos pequenos: "60% da carteira (PETR4, SUZB3, SMTO3)"."""
        holdings = [
            (str(item.get("ticker", "")), float(item.get("weight") or 0.0)) for item in portfolio
        ]
        if not holdings or len(holdings) > MAX_HOLDINGS_FOR_SUBSETS:
            return
        for size in range(2, min(MAX_SUBSET_SIZE, len(holdings)) + 1):
            for group in combinations(holdings, size):
                total = sum(weight for _, weight in group)
                label = "soma dos pesos de " + ", ".join(ticker for ticker, _ in group)
                self._record_derived(total, label)
                self._record_derived(total * 100, f"{label} em pontos percentuais")

    def _index_weighted_averages(
        self,
        snapshot: dict[str, Any],
        portfolio: list[dict[str, Any]],
    ) -> None:
        """Média ponderada de cada campo fundamentalista pela carteira."""
        fundamentals = snapshot.get("fundamental_data") or {}
        if not isinstance(fundamentals, dict):
            return
        weight_by_ticker = {
            str(item.get("ticker", "")).upper(): float(item.get("weight") or 0.0)
            for item in portfolio
        }
        fields: dict[str, float] = defaultdict(float)
        covered: dict[str, float] = defaultdict(float)
        for ticker, values in fundamentals.items():
            weight = weight_by_ticker.get(str(ticker).upper(), 0.0)
            if not weight or not isinstance(values, dict):
                continue
            self._index_standard_multiples(str(ticker), values)
            for field_name, value in values.items():
                if isinstance(value, bool) or not isinstance(value, int | float):
                    continue
                fields[field_name] += weight * float(value)
                covered[field_name] += weight
        for field_name, total in fields.items():
            share = covered[field_name]
            if share <= 0:
                continue
            self._record_derived(total, f"média ponderada de {field_name}")
            self._record_derived(
                total * 100, f"média ponderada de {field_name} em pontos percentuais"
            )
            self._record_derived(total / share, f"média ponderada normalizada de {field_name}")
            self._record_derived(share * 100, f"cobertura de {field_name} em pontos percentuais")
            self._record_derived((1 - share) * 100, f"lacuna de {field_name} em pontos percentuais")

    def _index_unit_conversions(self) -> None:
        """Mudanças de unidade que o texto financeiro faz por convenção.

        `return_on_equity: 0.13366` vira "ROE de 13,4%"; `total_revenue:
        91670847488` vira "receita de R$ 91,7 bi". Nenhuma das duas é invenção,
        e contá-las como tal produziria uma taxa de alucinação inflada por
        ingenuidade do verificador.
        """
        conversions = (
            (100.0, "conversão percentual"),
            (0.01, "conversão de percentual para fração"),
            (1e-3, "expresso em milhares"),
            (1e-6, "expresso em milhões"),
            (1e-9, "expresso em bilhões"),
            (1e-12, "expresso em trilhões"),
        )
        for value, path in self._raw_values:
            if value == 0.0:
                continue
            for factor, label in conversions:
                self._record_derived(value * factor, f"{label} de {path}")

    def _index_standard_multiples(self, ticker: str, values: dict[str, Any]) -> None:
        """Múltiplos convencionais formados por dois campos do próprio snapshot."""
        ratios = (
            ("enterprise_value", "ebitda", "EV/EBITDA"),
            ("total_debt", "ebitda", "dívida/EBITDA"),
            ("total_debt", "market_cap", "dívida/valor de mercado"),
            ("net_income_to_common", "total_revenue", "margem líquida"),
        )
        for numerator_key, denominator_key, label in ratios:
            numerator = values.get(numerator_key)
            denominator = values.get(denominator_key)
            if not isinstance(numerator, int | float) or not isinstance(denominator, int | float):
                continue
            if isinstance(numerator, bool) or isinstance(denominator, bool) or not denominator:
                continue
            ratio = numerator / denominator
            self._record_derived(ratio, f"{label} de {ticker}")
            self._record_derived(ratio * 100, f"{label} de {ticker} em pontos percentuais")

    def _index_coverage(
        self,
        snapshot: dict[str, Any],
        portfolio: list[dict[str, Any]],
    ) -> None:
        """Cobertura por contagem: "dados ausentes para 12 dos 13 ativos (92%)"."""
        total = len(portfolio)
        if not total:
            return
        for section_name in ("fundamental_data", "market_data", "sentiment_data"):
            section = snapshot.get(section_name) or {}
            if not isinstance(section, dict):
                continue
            # Duas leituras de "tem dado": nenhuma lacuna declarada, e pelo menos
            # um campo numérico preenchido. Um agente que conta ativos sem
            # fundamento pode usar qualquer uma das duas.
            for criterion, suffix in (
                (lambda values: not values.get("data_gaps"), "sem lacuna declarada"),
                (_has_numeric_field, "com algum campo numérico"),
            ):
                with_data = sum(
                    1
                    for values in section.values()
                    if isinstance(values, dict) and criterion(values)
                )
                for count, label in ((with_data, "com"), (total - with_data, "sem")):
                    self._record_derived(
                        float(count), f"ativos {label} {section_name} ({suffix})"
                    )
                    self._record_derived(
                        100.0 * count / total,
                        f"percentual de ativos {label} {section_name} ({suffix})",
                    )

    def classify(self, mention: Mention) -> Verdict:
        if mention.kind == "ticker":
            ticker = mention.raw.upper()
            if ticker in self.portfolio_tickers:
                return Verdict(mention, "grounded", "ticker presente na carteira")
            if ticker in self.mentioned_tickers:
                return Verdict(mention, "derived", "ticker citado nos dados externos do snapshot")
            return Verdict(mention, "ungrounded", "ticker ausente da carteira e dos dados")

        decimals = min(mention.decimals, MAX_DECIMALS)
        # O sinal fica fora da extração ("-10,3%" chega como "10,3"), então as
        # duas polaridades são testadas antes de acusar qualquer coisa.
        signed = [
            signal * candidate for candidate in mention.candidates for signal in (1.0, -1.0)
        ]
        for candidate in signed:
            path = self._lookup(self.values, candidate, decimals)
            if path is not None:
                return Verdict(mention, "grounded", path)
        for candidate in signed:
            label = self._lookup(self.derived, candidate, decimals)
            if label is not None:
                return Verdict(mention, "derived", label)
        if mention.comparative:
            return Verdict(
                mention, "uncheckable", "afirmação comparativa: não é uma consulta ao snapshot"
            )
        return Verdict(mention, "ungrounded", "valor não encontrado no snapshot")


def check_text(text: str, index: SnapshotIndex) -> list[Verdict]:
    return [index.classify(mention) for mention in extract_mentions(text)]


def diagnosis_texts(output: dict[str, Any]) -> list[str]:
    """Campos textuais do diagnóstico final que carregam afirmações factuais."""
    texts = [str(output.get("justification") or ""), str(output.get("profile_alignment") or "")]
    for key in ("positive_factors", "negative_factors"):
        texts.extend(str(item) for item in output.get(key) or [])
    return [text for text in texts if text.strip()]


def summarize(verdicts: list[Verdict]) -> dict[str, Any]:
    counts = {"grounded": 0, "derived": 0, "ungrounded": 0, "uncheckable": 0}
    ungrounded_tickers = 0
    for verdict in verdicts:
        counts[verdict.status] += 1
        if verdict.status == "ungrounded" and verdict.mention.kind == "ticker":
            ungrounded_tickers += 1
    total = sum(counts.values())
    checkable = total - counts["uncheckable"]
    return {
        "mentions": total,
        **counts,
        "ungrounded_rate": 100.0 * counts["ungrounded"] / checkable if checkable else 0.0,
        "ungrounded_tickers": ungrounded_tickers,
    }
