"""Output scrub: replace PII-looking strings in text (answers and shown SQL)."""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from talk_to_data_slackbot.guardrails.pii import luhn_valid


@dataclass(frozen=True)
class ScrubResult:
    text: str
    redactions: list[str] = field(default_factory=list)


_SECRET = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|xox[abprs]-[A-Za-z0-9-]{10,}|xapp-[A-Za-z0-9-]{10,})")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_SSN = re.compile(r"(?<![\d-])\d{3}-\d{2}-\d{4}(?![\d-])")
_CARD = re.compile(r"(?<![\d-])(?:\d[ -]?){12,18}\d(?![\d-])")
_PHONE = re.compile(r"(?<![\d-])(?:\+?\d{1,2}[\s.-])?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?![\d-])")
_IP = re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])")


def scrub(text: str, secrets: Iterable[str] = ()) -> ScrubResult:
    found: list[str] = []

    def sub(kind: str, pattern: re.Pattern[str], text: str, keep=lambda m: True) -> str:
        def repl(m: re.Match[str]) -> str:
            if not keep(m.group(0)):
                return m.group(0)
            if kind not in found:
                found.append(kind)
            return f"[redacted {kind}]"

        return pattern.sub(repl, text)

    for secret in secrets:
        if len(secret) >= 8 and secret in text:
            text = text.replace(secret, "[redacted secret]")
            if "secret" not in found:
                found.append("secret")
    text = sub("secret", _SECRET, text)
    text = sub("email", _EMAIL, text)
    text = sub("ssn", _SSN, text)
    text = sub("card", _CARD, text, keep=luhn_valid)
    text = sub("phone", _PHONE, text)
    text = sub("ip", _IP, text)
    return ScrubResult(text, found)
