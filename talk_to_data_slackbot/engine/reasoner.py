from __future__ import annotations

from typing import Protocol

from talk_to_data_slackbot.engine.types import ReasonerResult


class Reasoner(Protocol):
    def run(self, question: str) -> ReasonerResult: ...
