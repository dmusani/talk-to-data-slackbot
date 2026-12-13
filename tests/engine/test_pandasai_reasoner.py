import os

import pandas as pd
import pytest
from pandasai.core.response import (
    ChartResponse,
    DataFrameResponse,
    ErrorResponse,
    NumberResponse,
    StringResponse,
)

from talk_to_data_slackbot.engine.pandasai_reasoner import PandasAIReasoner
from talk_to_data_slackbot.engine.sqlgate import SqlGate
from talk_to_data_slackbot.semantic.loader import load_columns

ENV = {"DB_HOST": "h", "DB_PORT": "5432", "DB_NAME": "d", "DB_USER": "u", "DB_PASS": "p"}


class FakeAgent:
    def __init__(self, response, sqls=("SELECT 1",)):
        self.response, self.asked = response, None
        self.gate = SqlGate(frozenset(load_columns()), load_columns(), 100_000)
        self.gate.sqls.extend(sqls)

    def chat(self, question):
        self.asked = question
        return self.response


def reasoner(response, sqls=("SELECT 1",)):
    agent = FakeAgent(response, sqls)
    r = PandasAIReasoner(ENV, llm_model="m", agent_factory=lambda: agent)
    return r, agent


def test_number_response_formats_text_and_returns_last_sql():
    r, _ = reasoner(NumberResponse(8794), sqls=("SELECT bad", "SELECT 2"))
    out = r.run("How many paid subscriptions are currently active?")
    assert "8,794" in out.text and out.sql == "SELECT 2" and out.data is None


def test_string_response_passes_through():
    r, _ = reasoner(StringResponse("There are 8,794 paid subscriptions (free excluded)."))
    assert r.run("q").text == "There are 8,794 paid subscriptions (free excluded)."


def test_dataframe_response_becomes_column_data():
    r, _ = reasoner(DataFrameResponse(pd.DataFrame({"country": ["US", "EU"], "n": [1, 2]})))
    out = r.run("q")
    assert out.data == {"country": {0: "US", 1: "EU"}, "n": {0: 1, 1: 2}}


def test_null_aggregate_is_no_data_not_nan():
    r, _ = reasoner(NumberResponse(float("nan")))
    assert r.run("q").data == {}


def test_empty_dataframe_is_no_data():
    r, _ = reasoner(DataFrameResponse(pd.DataFrame({"a": []})))
    out = r.run("q")
    assert out.data == {} and out.text == ""


def test_zero_rows_from_sql_means_no_data_even_if_the_model_wrote_a_sentence():
    agent = FakeAgent(StringResponse("There are 5 users in Atlantis."))
    agent.gate.row_counts.append(0)
    r = PandasAIReasoner(ENV, llm_model="m", agent_factory=lambda: agent)
    out = r.run("q")
    assert out.data == {} and "5 users" not in out.text


def test_error_response_raises():
    r, _ = reasoner(ErrorResponse(error="boom"))
    with pytest.raises(RuntimeError):
        r.run("q")


def test_chart_response_declines():
    r, _ = reasoner(ChartResponse("chart.png", "plt.plot()"))
    assert "can't draw charts" in r.run("q").text


def test_question_is_wrapped_with_answer_style_instructions():
    r, agent = reasoner(NumberResponse(1))
    r.run("How many users signed up in 2025?")
    assert agent.asked.startswith("How many users signed up in 2025?")
    assert "definition" in agent.asked and "percentage" in agent.asked


def test_a_fresh_agent_is_built_for_every_question():
    made = []

    def factory():
        made.append(1)
        return FakeAgent(NumberResponse(1))

    r = PandasAIReasoner(ENV, llm_model="m", agent_factory=factory)
    r.run("a")
    r.run("b")
    assert len(made) == 2


def test_retry_cap_is_three_and_session_options_set(monkeypatch):
    import pandasai as pai

    monkeypatch.delenv("PGOPTIONS", raising=False)
    PandasAIReasoner(ENV, llm_model="m", agent_factory=lambda: FakeAgent(NumberResponse(1)))
    assert pai.config.get().max_retries == 3
    assert "statement_timeout=10000" in os.environ["PGOPTIONS"]
    assert "default_transaction_read_only=on" in os.environ["PGOPTIONS"]


def test_llm_calls_have_a_timeout_by_default_and_it_can_be_overridden():
    import pandasai as pai

    PandasAIReasoner(ENV, llm_model="m", agent_factory=lambda: FakeAgent(NumberResponse(1)))
    assert pai.config.get().llm.params["timeout"] == 30
    PandasAIReasoner({**ENV, "LLM_TIMEOUT_SECONDS": "12"}, llm_model="m",
                     agent_factory=lambda: FakeAgent(NumberResponse(1)))
    assert pai.config.get().llm.params["timeout"] == 12
