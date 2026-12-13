import sqlglot

from talk_to_data_slackbot.engine.aliases import resolve_aliases
from talk_to_data_slackbot.semantic.loader import load_columns

COLS = load_columns()


def norm(sql):
    return sqlglot.parse_one(sql, read="postgres").sql("postgres")


def check(sql, expected):
    assert resolve_aliases(sql, COLS) == norm(expected)


def test_alias_becomes_real_column_and_keeps_output_name():
    check("SELECT subscription_plan, COUNT(*) FROM subscriptions GROUP BY subscription_plan",
          "SELECT plan AS subscription_plan, COUNT(*) FROM subscriptions GROUP BY plan")


def test_calculated_column_is_inlined():
    check("SELECT AVG(subscription_length_days) FROM subscriptions WHERE subscription_plan = 'annual'",
          "SELECT AVG((CAST(COALESCE(end_date, CURRENT_DATE) AS DATE) - CAST(start_date AS DATE))) "
          "FROM subscriptions WHERE plan = 'annual'")


def test_qualifier_is_kept():
    check("SELECT s.subscription_plan FROM subscriptions AS s",
          "SELECT s.plan AS subscription_plan FROM subscriptions AS s")


def test_query_defined_alias_is_left_alone():
    sql = "SELECT plan AS subscription_plan FROM subscriptions WHERE status = 'active'"
    assert resolve_aliases(sql, COLS) == norm(sql)


def test_real_column_names_untouched():
    sql = "SELECT plan, COUNT(*) FROM subscriptions GROUP BY plan"
    assert resolve_aliases(sql, COLS) == norm(sql)


def test_alias_in_another_table_resolved_by_tables_in_query():
    check("SELECT device, COUNT(*) FROM users GROUP BY device",
          "SELECT device_type AS device, COUNT(*) FROM users GROUP BY device_type")


def test_join_resolves_each_alias_to_its_own_table():
    check("SELECT payment_method, SUM(payment_amount) FROM payments p JOIN subscriptions s "
          "ON p.subscription_id = s.subscription_id WHERE subscription_status = 'active' GROUP BY payment_method",
          "SELECT method AS payment_method, SUM(amount_usd) FROM payments p JOIN subscriptions s "
          "ON p.subscription_id = s.subscription_id WHERE status = 'active' GROUP BY method")


def test_column_read_from_a_cte_output_is_not_rewritten():
    check("WITH f AS (SELECT trial_outcome FROM trials) SELECT trial_outcome, COUNT(*) FROM f GROUP BY trial_outcome",
          "WITH f AS (SELECT outcome AS trial_outcome FROM trials) "
          "SELECT trial_outcome, COUNT(*) FROM f GROUP BY trial_outcome")


def test_filter_inside_cte_resolved_but_use_downstream_left_alone():
    check("WITH f AS (SELECT trial_outcome FROM trials WHERE trial_outcome IN ('converted', 'canceled')) "
          "SELECT COUNT(*) FILTER (WHERE trial_outcome = 'converted') FROM f",
          "WITH f AS (SELECT outcome AS trial_outcome FROM trials WHERE outcome IN ('converted', 'canceled')) "
          "SELECT COUNT(*) FILTER (WHERE trial_outcome = 'converted') FROM f")


def test_qualified_column_of_a_cte_is_not_rewritten():
    check("WITH f AS (SELECT trial_outcome FROM trials) SELECT f.trial_outcome FROM f",
          "WITH f AS (SELECT outcome AS trial_outcome FROM trials) SELECT f.trial_outcome FROM f")


def test_column_read_from_a_derived_table_is_not_rewritten():
    check("SELECT x.trial_outcome FROM (SELECT trial_outcome FROM trials) AS x",
          "SELECT x.trial_outcome FROM (SELECT outcome AS trial_outcome FROM trials) AS x")


def test_real_table_alias_still_resolved_next_to_a_cte():
    check("WITH f AS (SELECT user_id FROM subscriptions) "
          "SELECT device, COUNT(*) FROM users u JOIN f ON u.user_id = f.user_id GROUP BY device",
          "WITH f AS (SELECT user_id FROM subscriptions) "
          "SELECT device_type AS device, COUNT(*) FROM users u JOIN f ON u.user_id = f.user_id GROUP BY device_type")
