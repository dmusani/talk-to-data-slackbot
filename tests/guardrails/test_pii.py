from talk_to_data_slackbot.guardrails.pii import (
    check_pii,
    check_pii_columns,
    check_pii_values,
    luhn_valid,
)


def column(values):
    return dict(enumerate(values))


def test_name_patterns():
    cols = ["email", "user_email", "Phone", "dob", "adobe_sales", "headphones", "country"]
    assert check_pii_columns(cols) == ["email", "user_email", "Phone", "dob"]


def test_value_email_flagged():
    data = {"contact": column([f"user{i}@example.com" for i in range(10)])}
    assert check_pii_values(data) == {"contact": "email"}
    assert check_pii(data) == {"contact": "email values"}


def test_value_below_threshold_not_flagged():
    values = ["a@b.com", "c@d.com"] + [f"plain text {i}" for i in range(8)]
    assert check_pii_values({"notes": column(values)}) == {}


def test_luhn_card():
    assert luhn_valid("4111 1111 1111 1111") is True
    assert luhn_valid("1234 5678 9012 3456") is False
    flagged = check_pii_values({"c": column(["4111 1111 1111 1111"] * 5)})
    assert flagged == {"c": "credit card"}
    assert check_pii_values({"c": column(["1234 5678 9012 3456"] * 5)}) == {}


def test_plain_ids_not_phone():
    ids = [str(4155550100 + i) for i in range(10)]
    assert check_pii_values({"id": column(ids)}) == {}


def test_phone_with_separators_flagged():
    data = {"p": column([f"415-555-01{i:02d}" for i in range(10)])}
    assert check_pii_values(data) == {"p": "phone"}


def test_users_table_clean():
    data = {
        "user_id": column([1, 2, 3]),
        "signup_date": column(["2026-01-01", "2026-01-02", "2026-01-03"]),
        "country": column(["US", "EU", "India"]),
        "device_type": column(["Web", "iOS", "Android"]),
    }
    assert check_pii(data) == {}


def test_nulls_are_skipped():
    data = {"e": column([None, float("nan")] + [f"u{i}@x.com" for i in range(4)])}
    assert check_pii_values(data) == {"e": "email"}
