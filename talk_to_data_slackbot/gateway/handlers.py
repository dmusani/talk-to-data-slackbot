"""Slack event handlers. Knows Slack and the ask function; nothing about PandasAI, OpenAI or the DB."""
from __future__ import annotations

import re
import threading
from collections import OrderedDict
from collections.abc import Callable

from talk_to_data_slackbot.engine.types import Answer
from talk_to_data_slackbot.gateway.format import to_blocks

_MENTION = re.compile(r"<@[A-Z0-9]+>")
NEED_QUESTION = "What would you like to know? Ask me a question about users, trials, subscriptions, payments or sessions."
THINKING = "Thinking…"
FAILED = "Sorry, I couldn't answer that just now. Please try again."


class _Seen:
    """Bounded set of recent event ids, to ignore Slack retries."""

    def __init__(self, size: int = 1000):
        self._ids: OrderedDict[str, None] = OrderedDict()
        self._size, self._lock = size, threading.Lock()

    def first_time(self, event_id: str | None) -> bool:
        if not event_id:
            return True
        with self._lock:
            if event_id in self._ids:
                return False
            self._ids[event_id] = None
            if len(self._ids) > self._size:
                self._ids.popitem(last=False)
            return True


def register(app, ask_fn: Callable[[str, str], Answer]) -> None:
    seen = _Seen()

    def handle(event: dict, body: dict, client) -> None:
        if event.get("bot_id") or not seen.first_time((body or {}).get("event_id")):
            return
        channel = event["channel"]
        thread_ts = event.get("thread_ts") or event["ts"]
        text = _MENTION.sub("", event.get("text", "")).strip()
        if not text:
            client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=NEED_QUESTION)
            return
        thinking = client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=THINKING)
        try:
            answer = ask_fn(text, event.get("user", "unknown"))
            client.chat_update(channel=channel, ts=thinking["ts"], text=answer.text[:300],
                               blocks=to_blocks(answer))
        except Exception:
            client.chat_update(channel=channel, ts=thinking["ts"], text=FAILED)

    @app.event("app_mention")
    def on_mention(event, body, client):
        handle(event, body, client)

    @app.event("message")
    def on_message(event, body, client):
        # Channel messages arrive as app_mention too; only DMs are handled here, and edits are skipped.
        if event.get("channel_type") == "im" and not event.get("subtype"):
            handle(event, body, client)
