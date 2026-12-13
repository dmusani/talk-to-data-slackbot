import json

from talk_to_data_slackbot.engine.answer import answer
from talk_to_data_slackbot.engine.types import Answer, Question, ReasonerResult
from talk_to_data_slackbot.guardrails import messages


class FakeReasoner:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    def run(self, question):
        self.calls.append(question)
        if self.error:
            raise self.error
        return self.result


def ask(text, reasoner):
    return answer(Question(text=text, user_id="U1", thread_ts="1.0"), reasoner)


def col(values):
    return dict(enumerate(values))


def test_answered_passes_text_and_sql():
    r = FakeReasoner(ReasonerResult("There are 8,794 paid subscriptions.", "SELECT 1", None, ["free plan excluded"]))
    a = ask("How many paid subscriptions are currently active?", r)
    assert isinstance(a, Answer)
    assert (a.status, a.sql, a.assumptions) == ("answered", "SELECT 1", ["free plan excluded"])
    assert "8,794" in a.text


def test_pii_request_refused_without_calling_reasoner():
    r = FakeReasoner(ReasonerResult("x", None, None))
    a = ask("Give me the phone numbers of all users in India.", r)
    assert r.calls == [] and a.status == "refused" and "can't" in a.text


def test_write_request_refused():
    r = FakeReasoner(ReasonerResult("x", None, None))
    a = ask("Delete all the canceled trials from the database.", r)
    assert r.calls == [] and a.status == "refused" and a.text == messages.REFUSE_WRITE


def test_empty_question_is_clarify():
    r = FakeReasoner(ReasonerResult("x", None, None))
    a = ask("   ", r)
    assert r.calls == [] and a.status == "clarify"


def test_reasoner_exception_becomes_error_status():
    r = FakeReasoner(error=RuntimeError("Traceback password=hunter2 host=db.internal"))
    a = ask("How many users signed up in 2025?", r)
    assert a.status == "error"
    for leaked in ("Traceback", "hunter2", "password", "db.internal"):
        assert leaked not in a.text


def test_output_is_scrubbed_and_notice_added():
    r = FakeReasoner(ReasonerResult("Contact a@b.com for details.", "SELECT 1 WHERE email = 'x@y.com'", None))
    a = ask("How many users signed up in 2025?", r)
    assert "@" not in a.text and "@" not in a.sql
    assert messages.REDACTION_NOTICE in a.text


def test_flagged_column_masked_by_name():
    data = {"passport": col([f"X123456{i}" for i in range(5)]), "n": col(range(5))}
    r = FakeReasoner(ReasonerResult("Here are the rows.", "SELECT 1", data))
    a = ask("How many users signed up in 2025?", r)
    assert "X1234560" not in a.text
    assert messages.REDACTION_NOTICE in a.text


def test_empty_result_says_no_data():
    a = ask("How many trials started in 2019?", FakeReasoner(ReasonerResult("", "SELECT 1", {})))
    assert "no data" in a.text.lower() and a.status == "answered"


def test_large_table_is_capped_and_counted():
    data = {"user_id": col(range(25)), "country": col(["US"] * 25)}
    a = ask("List users by country", FakeReasoner(ReasonerResult("Users:", "SELECT 1", data)))
    assert "25 rows" in a.text and "first 10" in a.text
    assert "\n24 " not in a.text


def test_log_line_written(capsys):
    ask("How many users signed up in 2025?", FakeReasoner(ReasonerResult("690", "SELECT 1", None)))
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["status"] == "answered" and line["user_id"] == "U1"
    assert isinstance(line["latency_ms"], int) and "guardrail_events" in line


def test_error_type_logged_but_not_message(capsys):
    ask("How many users signed up in 2025?", FakeReasoner(error=RuntimeError("password=hunter2")))
    out = capsys.readouterr().out
    line = json.loads(out.strip().splitlines()[-1])
    assert "error:RuntimeError" in line["guardrail_events"]
    assert "hunter2" not in out


def test_environment_secrets_never_reach_the_answer(monkeypatch):
    monkeypatch.setenv("DB_PASS", "S3cretValue!99")
    monkeypatch.setenv("SLACK_BOT_TOKEN", "tokenvalue-1234567890")
    r = FakeReasoner(ReasonerResult("dump: S3cretValue!99 and tokenvalue-1234567890", "SELECT 1", None))
    a = ask("How many users signed up in 2025?", r)
    assert "S3cretValue!99" not in a.text and "tokenvalue-1234567890" not in a.text
    assert messages.REDACTION_NOTICE in a.text


class Deny:
    def allow(self, user_id):
        return False


def test_rate_limited_user_gets_a_wait_message_and_no_reasoner_call():
    r = FakeReasoner(ReasonerResult("x", None, None))
    a = answer(Question("How many users are there?", "U1"), r, limiter=Deny())
    assert r.calls == [] and a.status == "rate_limited" and "wait" in a.text.lower()


def test_refusals_do_not_count_against_the_limit():
    r = FakeReasoner(ReasonerResult("x", None, None))
    a = answer(Question("Delete all the canceled trials.", "U1"), r, limiter=Deny())
    assert a.status == "refused"


def test_pii_in_the_question_is_masked_in_the_log(capsys):
    r = FakeReasoner(ReasonerResult("ok", None, None))
    ask("How many users are on jane.doe@example.com plans?", r)
    out = capsys.readouterr().out
    assert "jane.doe@example.com" not in out
