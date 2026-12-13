import pytest

from talk_to_data_slackbot.guardrails.output import scrub


@pytest.mark.parametrize("text, kind, marker", [
    ("write to a@b.com today", "email", "[redacted email]"),
    ("call 415-555-0199 now", "phone", "[redacted phone]"),
    ("ssn 123-45-6789 here", "ssn", "[redacted ssn]"),
    ("card 4111 1111 1111 1111 used", "card", "[redacted card]"),
    ("host 10.0.0.1 seen", "ip", "[redacted ip]"),
])
def test_each_kind_is_redacted(text, kind, marker):
    r = scrub(text)
    assert marker in r.text
    assert r.redactions == [kind]


def test_sql_literal_is_scrubbed():
    r = scrub("SELECT * FROM users WHERE email = 'x@y.com'")
    assert "@" not in r.text and r.redactions == ["email"]


def test_numbers_and_dates_untouched():
    text = ("8794 paid subscriptions; revenue $2,076,028 (1,453,128 monthly); conversion 50.03%; "
            "data from 2026-09-24 to 2026-10-04; average 10.49 minutes; 2076028")
    r = scrub(text)
    assert r.text == text and r.redactions == []


def test_non_luhn_digits_untouched():
    r = scrub("order 1234 5678 9012 3456 shipped")
    assert r.redactions == []


def test_multiple_kinds_reported_once_each():
    r = scrub("a@b.com and c@d.com, 415-555-0199")
    assert sorted(r.redactions) == ["email", "phone"]


def test_api_key_shapes_are_redacted():
    text = "keys sk-abcdefghijklmnopqrstuvwxyz123456 xoxb-1234567890-abcdefghij xapp-1-A0123456789-abcdefghij"
    r = scrub(text)
    assert "sk-" not in r.text and "xoxb" not in r.text and "xapp" not in r.text
    assert r.redactions == ["secret"]


def test_known_secret_values_are_redacted():
    r = scrub("the password is hunter2hunter2 ok", secrets=["hunter2hunter2", "short"])
    assert "hunter2hunter2" not in r.text and r.redactions == ["secret"]
