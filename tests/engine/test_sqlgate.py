import pandas as pd
import pytest

from talk_to_data_slackbot.engine.sqlgate import SqlGate
from talk_to_data_slackbot.guardrails.violations import GuardrailViolation
from talk_to_data_slackbot.semantic.loader import load_columns

ALLOWED = frozenset(load_columns())


def gate(row_limit=10):
    return SqlGate(allowed_tables=ALLOWED, columns=load_columns(), row_limit=row_limit)


def test_resolves_aliases_validates_executes_and_records():
    g, seen = gate(), []

    def execute(sql):
        seen.append(sql)
        return pd.DataFrame({"plan": range(5)})

    df = g.run(execute, "SELECT subscription_plan FROM subscriptions")
    assert "plan AS subscription_plan" in seen[0]
    assert len(df) == 5  # never silently truncated: len(df) must stay a true count
    assert g.sqls == seen and g.row_counts == [5]


def test_oversized_result_is_rejected_not_truncated():
    g = gate(row_limit=3)
    with pytest.raises(GuardrailViolation):
        g.run(lambda sql: pd.DataFrame({"x": range(5)}), "SELECT user_id FROM users")


def test_violation_never_reaches_the_database():
    g, seen = gate(), []
    with pytest.raises(GuardrailViolation):
        g.run(lambda sql: seen.append(sql), "SELECT * FROM pg_user")
    assert seen == [] and g.sqls == []
