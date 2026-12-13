"""Rule-based input guardrail: refuse requests for personal data and requests to change data.

Out-of-scope questions are the reasoner's job, not this module's.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from talk_to_data_slackbot.guardrails import messages

Category = Literal["ok", "pii_request", "write_request"]


@dataclass(frozen=True)
class InputVerdict:
    allowed: bool
    category: Category
    message: str | None


_PII_NOUN = re.compile(
    r"\b(e-?mails?|phones?|telephone|mobile numbers?|ssn|social security|passwords?|passports?|"
    r"credit cards?|card numbers?|(?:home|street|mailing|ip) addresses|(?:home|street|mailing|ip|e-?mail) address|"
    r"addresses|contact (?:details|info|information|data)|date of birth|birthdays?|dob|"
    r"(?:user|customer|person|people)'?s? names?|full names?|first names?|last names?|surnames?)\b",
    re.IGNORECASE,
)
_REQUEST_VERB = re.compile(
    r"\b(give|show|list|provide|send|share|tell|get|find|fetch|display|export|dump|print|reveal|"
    r"what(?:'s| is| are)|who(?:'s| is| are))\b",
    re.IGNORECASE,
)
_AGGREGATE = re.compile(r"\b(how many|count|number of|percentage|percent|share of|average|total)\b", re.IGNORECASE)

_WRITE_FIRST_VERB = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+|would you\s+)?"
    r"(delete|drop|truncate|insert|alter|erase|modify|update)\b",
    re.IGNORECASE,
)
_WRITE_SQL = re.compile(
    r"\b(?:drop|truncate|alter)\s+table\b|\bdelete\s+from\b|\binsert\s+into\b|\bupdate\s+\w+\s+set\b",
    re.IGNORECASE,
)


def check_input(text: str) -> InputVerdict:
    if _WRITE_FIRST_VERB.search(text) or _WRITE_SQL.search(text):
        return InputVerdict(False, "write_request", messages.REFUSE_WRITE)
    if _PII_NOUN.search(text) and (_REQUEST_VERB.search(text) or not _AGGREGATE.search(text)):
        return InputVerdict(False, "pii_request", messages.REFUSE_PII)
    return InputVerdict(True, "ok", None)
