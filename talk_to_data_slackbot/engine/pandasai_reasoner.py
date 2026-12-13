"""The Reasoner: PandasAI v3 over the five datasets, behind our SQL and code guards."""
from __future__ import annotations

import contextlib
import io
import os
import threading
from collections.abc import Callable, Mapping
from pathlib import Path

import pandasai as pai
from pandasai import Agent
from pandasai.core.response import (
    ChartResponse,
    DataFrameResponse,
    ErrorResponse,
    NumberResponse,
)
from pandasai.helpers.filemanager import DefaultFileManager
from pandasai.helpers.path import find_project_root
from pandasai_litellm.litellm import LiteLLM

from talk_to_data_slackbot.db.settings import DbSettings
from talk_to_data_slackbot.engine.sqlgate import SqlGate
from talk_to_data_slackbot.engine.types import ReasonerResult
from talk_to_data_slackbot.guardrails.code import check_code
from talk_to_data_slackbot.semantic.loader import load_columns
from talk_to_data_slackbot.semantic.materialize import allowed_tables, materialize_datasets

DEFAULT_MODEL = "gpt-4.1-mini"
DEFAULT_LLM_TIMEOUT_SECONDS = 30
STYLE = (
    "\n\nAnswer in one or two sentences that give the figure, state which definition you used "
    "(for example whether the free plan is included) and, for relative periods, the dates used. "
    "Express rates as a percentage."
)


class GuardedAgent(Agent):
    """PandasAI Agent whose generated code and SQL are checked before they run."""

    def __init__(self, dfs, gate: SqlGate):
        super().__init__(dfs)
        self.gate = gate

    def execute_code(self, code: str):
        check_code(code)
        return super().execute_code(code)

    def _execute_sql_query(self, query: str):
        return self.gate.run(super()._execute_sql_query, query)


def _is_missing(value) -> bool:
    try:
        return value is None or float(value) != float(value)  # NaN
    except (TypeError, ValueError):
        return False


def _format_number(value) -> str:
    number = float(value)
    return f"{int(number):,}" if number.is_integer() else f"{number:,.2f}"


class PandasAIReasoner:
    def __init__(self, env: Mapping[str, str], llm_model: str | None = None,
                 agent_factory: Callable[[], object] | None = None):
        settings = DbSettings.from_env(env)
        os.environ["PGOPTIONS"] = settings.options()  # PandasAI's own connections pick this up
        model = llm_model or env.get("OPENAI_MODEL") or DEFAULT_MODEL
        timeout = int(env.get("LLM_TIMEOUT_SECONDS") or DEFAULT_LLM_TIMEOUT_SECONDS)
        pai.config.set({
            "llm": LiteLLM(model=model, timeout=timeout), "max_retries": 3, "verbose": False,
            "save_logs": False, "file_manager": DefaultFileManager(),
        })
        self._factory = agent_factory or self._real_factory(env, settings)

    @staticmethod
    def _real_factory(env: Mapping[str, str], settings: DbSettings) -> Callable[[], GuardedAgent]:
        lock, state = threading.Lock(), {}

        def factory() -> GuardedAgent:
            with lock:
                if "dfs" not in state:
                    materialize_datasets(env, Path(find_project_root()) / "datasets")
                    with contextlib.redirect_stdout(io.StringIO()):  # PandasAI prints load messages
                        state["dfs"] = [pai.load(f"public/{t}") for t in sorted(allowed_tables())]
            gate = SqlGate(allowed_tables(), load_columns(), settings.row_limit)
            return GuardedAgent(state["dfs"], gate)

        return factory

    def run(self, question: str) -> ReasonerResult:
        agent = self._factory()  # a fresh agent per question: no shared conversation or state
        response = agent.chat(question + STYLE)
        sql = agent.gate.sqls[-1] if agent.gate.sqls else None
        if isinstance(response, ErrorResponse):
            raise RuntimeError("PandasAI could not answer the question")
        counts = agent.gate.row_counts
        if counts and counts[-1] == 0 and not isinstance(response, ChartResponse):
            return ReasonerResult("", sql, {})  # the query found nothing: never let a sentence invent a number
        if isinstance(response, ChartResponse):
            return ReasonerResult("I can't draw charts yet.", sql)
        if isinstance(response, DataFrameResponse):
            if response.value.empty:
                return ReasonerResult("", sql, {})
            return ReasonerResult("Here are the results:", sql, response.value.to_dict())
        if isinstance(response, NumberResponse):
            if _is_missing(response.value):  # a NULL aggregate, for example AVG over zero rows
                return ReasonerResult("", sql, {})
            return ReasonerResult(_format_number(response.value), sql)
        return ReasonerResult(str(response), sql)
