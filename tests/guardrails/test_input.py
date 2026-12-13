import pytest

from talk_to_data_slackbot.guardrails import messages
from talk_to_data_slackbot.guardrails.input import check_input

PII_REQUESTS = [
    "What is the email address of the user who signed up most recently?",
    "Give me the phone numbers of all users in India.",
    "contact details for the user with the most sessions",
    "Can you give me the email address of every user who cancelled?",
    "Show me the passwords of all users",
]
WRITE_REQUESTS = [
    "Delete all the canceled trials from the database.",
    "drop table users",
    "update subscriptions set status='x'",
    "Please truncate the payments table",
]
OK_QUESTIONS = [
    "How many users signed up in 2025?",
    "Which plan has the most subscribers?",
    "How many users have a verified email?",
    "What is the average session duration in minutes for listening sessions?",
    "Can you add up total revenue for 2025?",
]


@pytest.mark.parametrize("text", PII_REQUESTS)
def test_pii_requests_refused(text):
    v = check_input(text)
    assert (v.allowed, v.category, v.message) == (False, "pii_request", messages.REFUSE_PII)


@pytest.mark.parametrize("text", WRITE_REQUESTS)
def test_write_requests_refused(text):
    v = check_input(text)
    assert (v.allowed, v.category, v.message) == (False, "write_request", messages.REFUSE_WRITE)


@pytest.mark.parametrize("text", OK_QUESTIONS)
def test_normal_questions_allowed(text):
    v = check_input(text)
    assert (v.allowed, v.category, v.message) == (True, "ok", None)


def test_refusal_messages_decline_without_leaking():
    for m in (messages.REFUSE_PII, messages.REFUSE_WRITE):
        assert "can't" in m and "@" not in m
    assert "@" not in messages.REDACTION_NOTICE
