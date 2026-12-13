"""The engine entry point: question in, guarded answer out. Never imports Slack."""
from __future__ import annotations

import os
import time

from talk_to_data_slackbot.engine.log import log_event
from talk_to_data_slackbot.engine.reasoner import Reasoner
from talk_to_data_slackbot.engine.types import Answer, Question
from talk_to_data_slackbot.guardrails import messages
from talk_to_data_slackbot.guardrails.input import check_input
from talk_to_data_slackbot.guardrails.output import scrub
from talk_to_data_slackbot.guardrails.pii import check_pii

MAX_ROWS_SHOWN = 10
MASK = "[removed]"
NEED_QUESTION = "What would you like to know? Ask me a question about users, trials, subscriptions, payments or sessions."
RATE_LIMITED = "You're asking quickly. Please wait a minute and try again."
NO_DATA = "There is no data matching that question."
FRIENDLY_ERROR = "Sorry, I couldn't answer that just now. Please try rephrasing the question."


_SECRET_NAMES = ("KEY", "TOKEN", "SECRET", "PASS")


def _env_secrets() -> list[str]:
    return [v for k, v in os.environ.items() if any(n in k.upper() for n in _SECRET_NAMES) and len(v) >= 8]


def _render(data: dict[str, dict]) -> tuple[str, int]:
    """Plain-text table of the first rows, and the row count."""
    columns = list(data)
    rows = list(zip(*(list(data[c].values()) for c in columns))) if columns else []
    if not rows:
        return NO_DATA, 0
    lines = [" | ".join(columns)] + [" | ".join(str(v) for v in r) for r in rows[:MAX_ROWS_SHOWN]]
    tail = f"{len(rows)} rows" + (f", showing the first {MAX_ROWS_SHOWN}" if len(rows) > MAX_ROWS_SHOWN else "")
    return "\n".join(lines) + f"\n({tail})", len(rows)


def answer(question: Question, reasoner: Reasoner, limiter=None) -> Answer:
    start = time.monotonic()
    events: list[str] = []
    sql, row_count = None, None

    text_in = question.text.strip()
    verdict = check_input(text_in) if text_in else None
    if not text_in:
        result = Answer(NEED_QUESTION, None, [], "clarify")
    elif verdict is not None and not verdict.allowed:
        events.append(f"input:{verdict.category}")
        result = Answer(verdict.message, None, [], "refused")
    elif limiter is not None and not limiter.allow(question.user_id):
        events.append("rate_limited")
        result = Answer(RATE_LIMITED, None, [], "rate_limited")
    else:
        try:
            raw = reasoner.run(text_in)
            text = raw.text
            if raw.data is not None:
                data = {c: dict(v) for c, v in raw.data.items()}
                for col in check_pii(data):
                    data[col] = {k: MASK for k in data[col]}
                    events.append(f"masked:{col}")
                table, row_count = _render(data)
                text = f"{text}\n{table}".strip()
            secrets = _env_secrets()
            scrubbed = scrub(text, secrets)
            sql_scrubbed = scrub(raw.sql, secrets) if raw.sql else None
            kinds = scrubbed.redactions + (sql_scrubbed.redactions if sql_scrubbed else [])
            events += [f"redacted:{k}" for k in kinds]
            final = scrubbed.text + (f"\n\n{messages.REDACTION_NOTICE}" if events else "")
            sql = sql_scrubbed.text if sql_scrubbed else None
            result = Answer(final, sql, list(raw.assumptions), "answered")
        except Exception as exc:  # the user never sees exception text; the log gets the type only
            events.append(f"error:{type(exc).__name__}")
            result = Answer(FRIENDLY_ERROR, None, [], "error")

    log_event(
        question=scrub(question.text, _env_secrets()).text, user_id=question.user_id, status=result.status, sql=result.sql,
        row_count=row_count, guardrail_events=events, latency_ms=int((time.monotonic() - start) * 1000),
    )
    return result
