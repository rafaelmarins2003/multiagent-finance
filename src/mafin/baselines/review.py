"""Reviewer output instructions, separate from the task's diagnosis instructions."""

import json

from mafin.diagnosis.inputs import DiagnosisInput
from mafin.diagnosis.prompts import SYSTEM_PROMPT, packet_view

REVIEW_PROMPT_VERSION = "mafin-review-prompt/en-2"

REVIEW_OUTPUT = """
This stage reviews the supplied answer; the diagnosis conventions above are the
criteria for the review. Return one JSON object with a required "concerns" list.
Each concern identifies a check_id, describes one concrete defect, and cites the
packet evidence behind it. Review each supplied check once and consolidate duplicate
concerns. If there is no grounded defect, return exactly {"concerns": []}.
The output for this stage is a review, with no "checks" or "observations" fields.

Use this finite procedure:
1. Visit the checks under review in their listed order. For each, compare the supplied
   status, gap reasons, citations and linked observations with the packet and contract.
2. Record a concern only for an identifiable mismatch. A check that passes needs no
   comment. Finding no defect is a valid outcome; there is no quota of objections.
3. After the last check, output the JSON object and finish. Do not restart the audit,
   revisit a passing check, or enumerate hypothetical defects that you already ruled out.
"""


def render_review_system(role_instructions: str) -> str:
    """Present the shared diagnosis contract as the candidate's criteria, not our task."""
    return (
        "You audit an existing diagnosis. Your task is to return a review.\n"
        "The diagnosis contract below defines what the supplied answer must satisfy.\n"
        "Its instructions to produce a diagnosis apply to that answer's author.\n\n"
        f"<diagnosis_contract>\n{SYSTEM_PROMPT}\n</diagnosis_contract>\n"
        f"{role_instructions}\n{REVIEW_OUTPUT}"
    )


def render_review_packet(packet: DiagnosisInput, presentation: str) -> str:
    """Keep the full evidence view without the instruction to output a diagnosis."""
    return (
        "Frozen diagnosis packet:\n"
        f"{json.dumps(packet_view(packet, presentation), ensure_ascii=False, indent=2)}"
    )
