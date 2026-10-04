"""Deterministic English evidence notes rendered from v2 evidence records (OD-01).

Each note restates exactly one record: its entity, value, dates, window and source.
Surface form varies by a seeded choice of template, date style and number style,
so the reading condition is not a fixed layout. Notes never describe admissibility,
freshness, conflicts or outcomes; those are left for the reader to establish. The
templates are data, so an evaluation-side extractor can measure how easily a
template-aware system recovers the records.
"""

from __future__ import annotations

import random
from datetime import date
from decimal import Decimal

from mafin.diagnosis.inputs import NUMERIC_UNITS, DiagnosisInput, Evidence, EvidenceNotes

NOTES_VERSION = "mafin-evidence-notes/1"
DATE_STYLES = ("iso", "day_month", "month_day")
NUMBER_STYLES = ("percent", "fraction")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")
NO_WINDOW = "without a stated measurement window"

WHEN = "{observed}; available {available}"
TEMPLATES: dict[str, tuple[str, ...]] = {
    "scope_declaration": (
        "Scope declaration recorded {observed} (available {available}): {text}",
        "{text} Scope declared {observed}; available {available}.",
    ),
    "declared_policy": (
        "Investor policy, effective {observed} and available {available}: {text}",
        "The investor's written policy (effective {observed}; available {available}) "
        "states: {text}",
    ),
    "news_note": (
        "News item about {entity}, dated {observed} and available {available}: {text}",
        "Press note concerning {entity} (" + WHEN + "): {text}",
    ),
    "position_weight": (
        "{entity} makes up {value} of the reported equity allocation, as of {observed} "
        "(available {available}).",
        "Position weight of {entity} in the reported allocation: {value}. Observed "
        "{observed}; available {available}.",
        "As of {observed}, {entity} represents {value} of the reported equity holdings "
        "(available {available}).",
    ),
    "sector": (
        "{entity} is classified in sector {text} (classification dated " + WHEN + ").",
        "Sector mapping recorded {observed} (available {available}): {entity} belongs to "
        "sector {text}.",
    ),
    "equity_fraction_of_total": (
        "Equity holdings account for {value} of the investor's investable financial assets "
        "as of {observed} (available {available}).",
        "Declared share of investable financial assets held in equities: {value}. Declared "
        "{observed}; available {available}.",
    ),
    "annualized_portfolio_volatility": (
        "Annualized volatility of the reported allocation {window}: {value}, measured "
        "{observed} and available {available}.",
        "The reported allocation's annualized volatility {window} is {value} (computed "
        + WHEN + ").",
    ),
    "annualized_asset_volatility": (
        "Annualized volatility of {entity} {window}: {value}, measured {observed} and "
        "available {available}.",
        "{entity} shows an annualized volatility of {value} {window} (computed " + WHEN + ").",
    ),
    "historical_return": (
        "{entity} returned {value} {window} (measured " + WHEN + ").",
        "Historical return of {entity} {window}: {value}. Measured {observed}; available "
        "{available}.",
    ),
    "obligation_due": (
        "Obligation {entity} falls due on {due} (recorded " + WHEN + ").",
        "Due date of obligation {entity}: {due}. Recorded {observed}; available {available}.",
    ),
    "obligation_active:true": (
        "Obligation {entity} is currently active (recorded " + WHEN + ").",
        "Status of obligation {entity} as of {observed}: active (available {available}).",
    ),
    "obligation_active:false": (
        "Obligation {entity} is no longer active (recorded " + WHEN + ").",
        "Status of obligation {entity} as of {observed}: not active (available {available}).",
    ),
    "funding_assignment:reported_slice": (
        "Obligation {entity} is to be paid from this equity allocation (recorded " + WHEN + ").",
        "Funding plan recorded {observed} (available {available}): obligation {entity} will "
        "be funded from the reported equity allocation.",
    ),
    "funding_assignment:other_resources": (
        "Obligation {entity} is to be paid from resources outside this equity allocation "
        "(recorded " + WHEN + ").",
        "Funding plan recorded {observed} (available {available}): obligation {entity} will "
        "be funded from other resources, not from this equity allocation.",
    ),
}
SOURCE_SUFFIX = " Source: {source}."


def template_key(record: Evidence) -> str:
    if record.metric in {"obligation_active", "funding_assignment"}:
        return f"{record.metric}:{record.value}"
    return record.metric


def format_date(value: date, style: str) -> str:
    if style == "iso":
        return value.isoformat()
    month = MONTHS[value.month - 1]
    if style == "day_month":
        return f"{value.day} {month} {value.year}"
    return f"{month} {value.day}, {value.year}"


def format_number(value: str, style: str) -> str:
    if style == "fraction":
        return value
    percent = Decimal(value) * 100
    text = f"{percent:f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"{text}%"


def format_window(window: str | None, style: str) -> str:
    if window is None:
        return NO_WINDOW
    start, end = (date.fromisoformat(part) for part in window.split("/"))
    return f"over the window from {format_date(start, style)} to {format_date(end, style)}"


def render_note(record: Evidence, rng: random.Random) -> str:
    templates = TEMPLATES[template_key(record)]
    template = templates[rng.randrange(len(templates))]
    date_style = DATE_STYLES[rng.randrange(len(DATE_STYLES))]
    number_style = NUMBER_STYLES[rng.randrange(len(NUMBER_STYLES))]
    fields = {
        "entity": record.entity,
        "observed": format_date(record.observation_date, date_style),
        "available": format_date(record.available_date, date_style),
        "window": format_window(record.window, date_style),
        "text": record.value,
        "value": format_number(record.value, number_style)
        if record.unit in NUMERIC_UNITS else record.value,
        "due": format_date(date.fromisoformat(record.value), date_style)
        if record.metric == "obligation_due" else "",
    }
    return template.format(**fields) + SOURCE_SUFFIX.format(source=record.source_ref)


def render_notes(packet: DiagnosisInput, seed: str) -> EvidenceNotes:
    """One note per record; the style of a record depends only on the seed and its ID."""
    return EvidenceNotes(
        version=NOTES_VERSION,
        language="en",
        texts={
            record.evidence_id: render_note(record, random.Random(f"{seed}:{record.evidence_id}"))
            for record in packet.evidence
        },
    )


def with_notes(packet: DiagnosisInput, seed: str) -> DiagnosisInput:
    data = packet.model_dump(mode="json")
    data["notes"] = render_notes(packet, seed).model_dump(mode="json")
    return DiagnosisInput.model_validate(data)


def trace_problems(record: Evidence, note: str) -> list[str]:
    """Every stipulated field of the record must be recoverable from its note."""
    problems = []

    def require(options: list[str], what: str) -> None:
        if not any(option in note for option in options):
            problems.append(f"{record.evidence_id}: note does not state its {what}")

    def dates(value: date) -> list[str]:
        return [format_date(value, style) for style in DATE_STYLES]

    require(dates(record.observation_date), "observation date")
    require(dates(record.available_date), "availability date")
    require([record.source_ref], "source")
    if record.entity not in {"sleeve", "investor", "reported_slice"}:
        require([record.entity], "entity")
    if record.unit in NUMERIC_UNITS:
        require([format_number(record.value, style) for style in NUMBER_STYLES], "value")
    elif record.metric == "obligation_due":
        require(dates(date.fromisoformat(record.value)), "due date")
    elif record.metric in {"scope_declaration", "declared_policy", "news_note", "sector"}:
        require([record.value], "text")
    if record.window is not None:
        require([format_window(record.window, style) for style in DATE_STYLES], "window")
    elif record.unit in NUMERIC_UNITS and record.metric != "position_weight" and (
        record.metric != "equity_fraction_of_total"
    ):
        require([NO_WINDOW], "absent window")
    return problems
