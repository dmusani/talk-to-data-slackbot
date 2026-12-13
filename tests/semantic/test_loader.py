from talk_to_data_slackbot.semantic.loader import load_columns


def test_load_columns_has_aliases_and_expressions():
    cols = {c["name"]: c for c in load_columns()["subscriptions"]}
    assert cols["plan"]["alias"] == "subscription_plan"
    assert cols["subscription_length_days"]["expression"].startswith("CAST(COALESCE(end_date")
    assert set(load_columns()) == {"users", "trials", "subscriptions", "payments", "sessions"}
