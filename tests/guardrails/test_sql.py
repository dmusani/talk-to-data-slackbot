import pytest

from talk_to_data_slackbot.guardrails.sql import validate_sql
from talk_to_data_slackbot.guardrails.violations import GuardrailViolation

ALLOWED = frozenset({"users", "trials", "subscriptions", "payments", "sessions"})

OK = [
    "SELECT COUNT(*) FROM subscriptions WHERE status = 'active' AND plan <> 'free'",
    "SELECT s.plan, SUM(p.amount_usd) FROM payments p JOIN subscriptions s ON p.subscription_id = s.subscription_id GROUP BY s.plan",
    "WITH x AS (SELECT user_id FROM sessions) SELECT COUNT(DISTINCT user_id) FROM x",
    "SELECT * FROM public.users LIMIT 5",
    "SELECT COUNT(DISTINCT email) FROM users",
    "SELECT date_trunc('month', payment_date) AS m, ROUND(SUM(amount_usd), 2) FROM payments GROUP BY 1",
    "SELECT to_char(signup_date, 'YYYY-MM') AS m, COUNT(*) FROM users GROUP BY 1",
    "SELECT AVG(CAST(COALESCE(end_date, CURRENT_DATE) AS DATE) - CAST(start_date AS DATE)) FROM subscriptions",
    "WITH a AS (SELECT user_id FROM users), b AS (SELECT user_id FROM a) SELECT COUNT(*) FROM b",
]
BAD = [
    "DROP TABLE users",
    "DELETE FROM trials WHERE outcome = 'canceled'",
    "SELECT 1; SELECT 2",
    "SELECT * FROM pg_user",
    "SELECT * FROM information_schema.tables",
    "SELECT pg_sleep(5)",
    "SELECT current_setting('server_version')",
    "SELECT * FROM secrets",
    "SELECT * FROM other.users",
    "SELECT email FROM users",
    "SELECT phone_number, user_id FROM users",
    "this is not sql",
    # bypasses found in the final review
    "SELECT query_to_xml('select * from secrets', true, false, '')",
    "SELECT table_to_xml('secrets', true, false, '')",
    "SELECT * FROM secret UNION ALL (WITH secret AS (SELECT 1) SELECT * FROM secret)",
    "SELECT MAX(email) FROM users",
    "SELECT string_agg(email, ',') FROM users",
    "SELECT array_agg(phone) FROM users",
]


@pytest.mark.parametrize("sql", OK)
def test_allowed_queries_pass(sql):
    validate_sql(sql, ALLOWED)


@pytest.mark.parametrize("sql", BAD)
def test_rejected_queries(sql):
    with pytest.raises(GuardrailViolation):
        validate_sql(sql, ALLOWED)
