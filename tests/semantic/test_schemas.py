import yaml

from talk_to_data_slackbot.semantic.materialize import TEMPLATES_DIR, allowed_tables

TABLES = ["users", "trials", "subscriptions", "payments", "sessions"]


def load(table):
    return yaml.safe_load((TEMPLATES_DIR / "public" / table / "schema.yaml").read_text())


def raw(table):
    """File text with whitespace collapsed, so wrapped lines don't split a phrase."""
    return " ".join((TEMPLATES_DIR / "public" / table / "schema.yaml").read_text().split())


def test_five_tables_allowed():
    assert allowed_tables() == frozenset(TABLES)


def test_templates_have_no_credentials():
    for t in TABLES:
        text = raw(t)
        assert "password" not in text.lower()
        assert "AIWorkflowsBootcamp" not in text
        assert "render.com" not in text


def test_relations_declared():
    for t in ("trials", "subscriptions", "payments"):
        assert load(t).get("relations"), t
    cols = {c["name"]: c for c in load("payments")["columns"]}
    assert "one-to-many" in cols["subscription_id"]["description"]


def test_definitions_present():
    subs = raw("subscriptions")
    for phrase in ("Active paying subscriptions", "Churned paying subscriptions",
                   "Cancellation rate", "includes the free plan"):
        assert phrase in subs, phrase
    trials = raw("trials")
    assert "converted" in trials and "outcome IS NULL" in trials
    assert "SUM(amount_usd)" in raw("payments")
    assert "signup_date" in raw("users")
    assert "30 days" in raw("sessions")


def test_percentage_rule_stated():
    assert "percentage" in raw("trials")
    assert "percentage" in raw("subscriptions")


def test_date_anchoring_stated():
    for t in ("users", "trials", "subscriptions", "payments", "sessions"):
        assert "latest date" in raw(t), t
        assert "CURRENT_DATE" in raw(t), t


def test_aliases_on_calculated_and_real_columns():
    subs = {c["name"]: c for c in load("subscriptions")["columns"]}
    assert subs["subscription_length_days"]["alias"] == "subscription_length_days"
    assert "expression" in subs["subscription_length_days"]
    assert subs["plan"]["alias"] == "subscription_plan"
    aliased = [(t, c) for t in TABLES for c in load(t)["columns"] if c.get("alias")]
    assert len(aliased) >= 10


def test_aliased_columns_tell_the_model_to_use_the_sql_column_name():
    for t in TABLES:
        names = {c["name"] for c in load(t)["columns"]}
        for c in load(t)["columns"]:
            alias = c.get("alias")
            if not alias or alias == c["name"]:
                continue
            assert alias not in names, (t, alias)
            assert f"use the column name {c['name']}" in c["description"], (t, c["name"])
