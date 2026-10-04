"""Template-aware extraction of evidence records from rendered notes (evaluation side).

This is not an agent. It knows the exact note templates and inverts them, which
measures how easily a system with template knowledge recovers the structured
records. A high recovery rate means the reading condition is hard only for readers
that do not know the templates; it must be reported rather than hidden (OD-01).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from mafin.diagnosis.inputs import NUMERIC_UNITS, DiagnosisInput, Evidence
from mafin.diagnosis.notes import MONTHS, NO_WINDOW, SOURCE_SUFFIX, TEMPLATES

MONTH = "|".join(MONTHS)
DATE = rf"(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}} (?:{MONTH}) \d{{4}}|(?:{MONTH}) \d{{1,2}}, \d{{4}})"
PLACEHOLDERS = {
    "entity": r"(?P<entity>[A-Z0-9][A-Za-z0-9-]*)",
    "value": r"(?P<value>-?\d+(?:\.\d+)?%?)",
    "observed": rf"(?P<observed>{DATE})",
    "available": rf"(?P<available>{DATE})",
    "due": rf"(?P<due>{DATE})",
    "window": rf"(?P<window>over the window from {DATE} to {DATE}|{re.escape(NO_WINDOW)})",
    "text": r"(?P<text>.+?)",
}


def _compile(template: str) -> re.Pattern:
    pattern, position = "", 0
    for match in re.finditer(r"\{(\w+)\}", template):
        pattern += re.escape(template[position:match.start()]) + PLACEHOLDERS[match.group(1)]
        position = match.end()
    pattern += re.escape(template[position:])
    suffix = re.escape(SOURCE_SUFFIX.split("{source}")[0]) + r"(?P<source>.+)\."
    return re.compile(f"^{pattern}{suffix}$")


PATTERNS = [(key, _compile(template)) for key, options in TEMPLATES.items() for template in options]


def parse_date(text: str) -> date:
    for layout in ("%Y-%m-%d", "%d %B %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(text, layout).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognized date {text!r}")


@dataclass(frozen=True)
class Extraction:
    matched_templates: int
    recovered: bool


def extract(record: Evidence, note: str) -> Extraction:
    """Whether the note alone yields the record's metric, entity, value, dates and window."""
    matches = [(key, m) for key, pattern in PATTERNS if (m := pattern.match(note))]
    if len(matches) != 1:
        return Extraction(len(matches), False)
    key, match = matches[0]
    groups = match.groupdict()
    metric, _, fixed_value = key.partition(":")
    checks = [
        metric == record.metric,
        groups.get("source") == record.source_ref,
        parse_date(groups["observed"]) == record.observation_date,
        parse_date(groups["available"]) == record.available_date,
    ]
    if groups.get("entity") is not None:
        checks.append(groups["entity"] == record.entity)
    if fixed_value:
        checks.append(fixed_value == record.value)
    elif record.unit in NUMERIC_UNITS:
        raw = groups["value"]
        value = Decimal(raw[:-1]) / 100 if raw.endswith("%") else Decimal(raw)
        checks.append(value == Decimal(record.value))
    elif groups.get("due") is not None:
        checks.append(parse_date(groups["due"]).isoformat() == record.value)
    elif groups.get("text") is not None:
        checks.append(groups["text"] == record.value)
    if "window" in groups:
        checks.append(_window(groups["window"]) == record.window)
    return Extraction(1, all(checks))


def _window(text: str) -> str | None:
    if text == NO_WINDOW:
        return None
    start, end = re.findall(DATE, text)
    return f"{parse_date(start).isoformat()}/{parse_date(end).isoformat()}"


def recovery(packets: list[DiagnosisInput]) -> dict[str, int]:
    notes = recovered = ambiguous = 0
    for packet in packets:
        if packet.notes is None:
            continue
        for record in packet.evidence:
            result = extract(record, packet.notes.texts[record.evidence_id])
            notes += 1
            recovered += result.recovered
            ambiguous += result.matched_templates > 1
    return {"notes": notes, "recovered": recovered, "ambiguous": ambiguous}
