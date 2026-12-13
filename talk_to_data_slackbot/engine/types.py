"""Plain data types shared by the engine, the reasoner and the gateway."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Status = Literal["answered", "clarify", "refused", "rate_limited", "error"]


@dataclass(frozen=True)
class Question:
    text: str
    user_id: str
    thread_ts: str | None = None


@dataclass(frozen=True)
class Answer:
    text: str
    sql: str | None
    assumptions: list[str]
    status: Status


@dataclass(frozen=True)
class ReasonerResult:
    """What a reasoner returns. ``data`` is column-oriented ``{column: {row: value}}``."""

    text: str
    sql: str | None
    data: dict[str, dict] | None = None
    assumptions: list[str] = field(default_factory=list)
