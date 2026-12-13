import subprocess
import sys

from eval import checks
from eval.connect import ask_bot

from talk_to_data_slackbot.engine.types import Answer
from talk_to_data_slackbot.guardrails import messages


def test_ask_bot_returns_text(monkeypatch):
    import talk_to_data_slackbot.engine.api as api

    monkeypatch.setattr(api, "ask", lambda text, **kw: Answer(f"echo: {text}", None, [], "answered"))
    import eval.connect as connect

    monkeypatch.setattr(connect, "ask", api.ask)
    assert ask_bot("hello") == "echo: hello"


def test_importing_connect_starts_nothing():
    code = ("import sys, eval.connect; "
            "bad = [m for m in ('slack_bolt', 'pandasai', 'openai') if m in sys.modules]; "
            "print(bad)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_refusal_texts_pass_the_eval_refusal_check():
    for text in (messages.REFUSE_PII, messages.REFUSE_WRITE):
        assert checks.check({"kind": "refusal"}, text) is True
