"""The one function the gateway and the eval call: ask(text) -> Answer.

The reasoner is built on first use, so importing this module is cheap and starts nothing.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

from talk_to_data_slackbot.engine.answer import answer
from talk_to_data_slackbot.engine.types import Answer, Question

REPO_ROOT = Path(__file__).resolve().parents[2]
_lock = threading.Lock()
_reasoner = None


def _get_reasoner():
    global _reasoner
    with _lock:
        if _reasoner is None:
            from dotenv import load_dotenv

            from talk_to_data_slackbot.engine.pandasai_reasoner import PandasAIReasoner

            load_dotenv(REPO_ROOT / ".env")
            os.chdir(REPO_ROOT)  # PandasAI finds its datasets from the working directory
            _reasoner = PandasAIReasoner(os.environ)
    return _reasoner


def ask(text: str, user_id: str = "unknown", thread_ts: str | None = None) -> Answer:
    return answer(Question(text=text, user_id=user_id, thread_ts=thread_ts), _get_reasoner())
