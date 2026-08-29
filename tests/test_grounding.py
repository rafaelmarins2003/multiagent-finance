"""Verificador de ancoragem factual (RAF-46).

Cada caso aqui saiu de um falso positivo real encontrado na auditoria manual
sobre a execução enriquecida. O teste existe para que a correção não se perca.
"""

import pytest

from mafin.analysis.grounding import (
    SnapshotIndex,
    check_text,
    diagnosis_texts,
    extract_mentions,
    number_candidates,
    summarize,
)

SNAPSHOT = {
    "as_of_date": "2026-05-12",
    "portfolio": [
        {"ticker": "PETR4", "weight": 0.4, "sector": "Energia"},
        {"ticker": "VALE3", "weight": 0.35, "sector": "Mineração"},
        {"ticker": "ITUB4", "weight": 0.25, "sector": "Financeiro"},
    ],
    "profile": {"risk_tolerance": "moderate", "horizon": "long"},
    "market_data": {
        "PETR4": {"ticker": "PETR4", "price": 38.42, "ma50": 28.985, "vol_30d": 0.312052},
    },
    "fundamental_data": {
        "PETR4": {
            "ticker": "PETR4",
            "return_on_equity": 0.13366,
            "total_revenue": 91670847488,
            "free_cashflow": -450554624,
            "enterprise_value": 800000000,
            "ebitda": 100000000,
            "data_gaps": [],
        },
        "VALE3": {"ticker": "VALE3", "data_gaps": ["fundamentals unavailable"]},
    },
    "macro_data": {"series": {"usd_brl": [{"date": "12/05/2026", "value": 4.8973}]}},
}


@pytest.fixture
def index():
    return SnapshotIndex(SNAPSHOT)


def status_of(text: str, index: SnapshotIndex) -> list[str]:
    return [verdict.status for verdict in check_text(text, index)]


def test_value_present_in_the_snapshot_is_grounded(index):
    assert status_of("O preço é de R$ 38,42.", index) == ["grounded"]


def test_ticker_in_the_portfolio_is_grounded_and_an_invented_one_is_not(index):
    verdicts = check_text("Risco em PETR4 e em CSZB3.", index)
    by_ticker = {verdict.mention.raw: verdict.status for verdict in verdicts}

    assert by_ticker["PETR4"] == "grounded"
    assert by_ticker["CSZB3"] == "ungrounded"


def test_percent_conversion_counts_as_derived_not_invented(index):
    """`return_on_equity: 0.13366` vira "ROE de 13,4%"."""
    assert status_of("ROE de 13,4%.", index) == ["derived"]


def test_scale_conversion_counts_as_derived(index):
    """`total_revenue: 91670847488` vira "R$ 91,7 bi"."""
    assert status_of("Receita de R$ 91,7 bi.", index) == ["derived"]


def test_negative_value_truncated_toward_zero_is_recognised(index):
    """`free_cashflow: -450554624` citado como "-R$ 450,5 mi"."""
    assert status_of("FCL negativo de R$ 450,5 mi.", index) == ["derived"]


def test_rounding_convention_of_the_text_is_accepted(index):
    """O texto arredonda 28,985 para cima; o Python arredonda para baixo."""
    assert status_of("Preço acima da MA50 de R$ 28,99.", index)[-1] == "grounded"


def test_truncated_value_is_accepted(index):
    """`usd_brl: 4.8973` citado como "4,89" em vez de 4,90."""
    assert status_of("Câmbio em R$ 4,89.", index) == ["grounded"]


def test_sector_and_holding_group_sums_are_derived(index):
    assert status_of("Energia e Financeiro somam 65% da carteira.", index) == ["derived"]
    assert status_of("PETR4 e VALE3 representam 75%.", index)[-1] == "derived"


def test_wrong_group_sum_is_flagged(index):
    """PETR4 + ITUB4 é 65%, não 90%: erro aritmético é achado, não ruído."""
    assert status_of("PETR4 e ITUB4 representam 90% da carteira.", index)[-1] == "ungrounded"


def test_standard_multiple_built_from_two_fields_is_derived(index):
    """EV/EBITDA = 800000000 / 100000000."""
    assert status_of("EV/EBITDA de 8,0x.", index) == ["derived"]


def test_data_coverage_counts_are_derived(index):
    assert status_of("Faltam fundamentos para 1 de 3 ativos (33,3%).", index)[-1] == "derived"


def test_comparative_statement_leaves_the_denominator(index):
    verdicts = check_text("Endividamento acima de 175 em vários ativos.", index)

    assert [verdict.status for verdict in verdicts] == ["uncheckable"]
    assert summarize(verdicts)["ungrounded_rate"] == 0.0


def test_range_bounds_are_both_uncheckable(index):
    verdicts = check_text("Volatilidade entre 27% e 81%.", index)

    assert {verdict.status for verdict in verdicts} == {"uncheckable"}


def test_invented_macro_rate_is_flagged(index):
    """O snapshot traz câmbio, não um CDI anualizado de 13,65%."""
    assert status_of("O CDI de 13,65% torna o yield pouco atraente.", index) == ["ungrounded"]


def test_number_candidates_cover_both_separator_conventions():
    assert 1234.56 in number_candidates("1.234,56")
    assert 12.3 in number_candidates("12,3")
    assert 1234.0 in number_candidates("1.234")


def test_trailing_punctuation_does_not_change_the_precision():
    mention = extract_mentions("P/L de 9,5.")[0]

    assert mention.decimals == 1
    # 95 é a leitura da vírgula como separador de milhar: ambígua, então ambas
    # entram e qualquer uma que case absolve a menção.
    assert mention.candidates == (9.5, 95.0)


def test_summary_excludes_uncheckable_from_the_rate(index):
    verdicts = [
        *check_text("Preço de R$ 38,42.", index),
        *check_text("Dívida acima de 900.", index),
        *check_text("Receita de R$ 12,7 zilhões em CSZB3.", index),
    ]
    stats = summarize(verdicts)

    assert stats["mentions"] == 4
    assert stats["uncheckable"] == 1
    assert stats["ungrounded"] == 2
    assert stats["ungrounded_tickers"] == 1
    # 2 infundadas entre 3 verificáveis: a comparativa sai do denominador.
    assert stats["ungrounded_rate"] == pytest.approx(200 / 3)


def test_diagnosis_texts_cover_every_factual_field():
    texts = diagnosis_texts(
        {
            "justification": "justificativa",
            "profile_alignment": "alinhamento",
            "positive_factors": ["positivo"],
            "negative_factors": ["negativo"],
            "confidence": 0.8,
        }
    )

    assert texts == ["justificativa", "alinhamento", "positivo", "negativo"]
