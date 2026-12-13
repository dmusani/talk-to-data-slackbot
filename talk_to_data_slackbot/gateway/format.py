"""Turn an Answer into Slack Block Kit sections (each text at most 3,000 characters)."""
from __future__ import annotations

from talk_to_data_slackbot.engine.types import Answer

LIMIT = 3000


def _chunks(text: str, size: int) -> list[str]:
    """Split on line breaks where possible, hard-split any line longer than ``size``."""
    out, current = [], ""
    for line in text.split("\n"):
        while len(line) > size:
            if current:
                out.append(current)
                current = ""
            out.append(line[:size])
            line = line[size:]
        if len(current) + len(line) + 1 > size and current:
            out.append(current)
            current = ""
        current = f"{current}\n{line}" if current else line
    if current:
        out.append(current)
    return out


def _section(text: str) -> dict:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def to_blocks(answer: Answer) -> list[dict]:
    blocks = [_section(c) for c in _chunks(answer.text, LIMIT)]
    if answer.status != "answered":
        return blocks
    details = []
    if answer.sql:
        details += [f"```{c}```" for c in _chunks(answer.sql, LIMIT - 6)]
    if answer.assumptions:
        details.append("\n".join(f"• {a}" for a in answer.assumptions))
    if details:
        blocks.append(_section("*How I got this*"))
        blocks += [_section(d) for d in details]
    return blocks
