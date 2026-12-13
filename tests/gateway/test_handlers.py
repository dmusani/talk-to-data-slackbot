from talk_to_data_slackbot.engine.types import Answer
from talk_to_data_slackbot.gateway.handlers import register


class FakeApp:
    def __init__(self):
        self.handlers = {}

    def event(self, name):
        def deco(fn):
            self.handlers[name] = fn
            return fn
        return deco


class FakeClient:
    def __init__(self):
        self.calls = []

    def chat_postMessage(self, **kw):
        self.calls.append(("post", kw))
        return {"ts": "9.9"}

    def chat_update(self, **kw):
        self.calls.append(("update", kw))


def setup(answer_text="There are 8,794.", error=None):
    asked = []

    def ask_fn(text, user_id):
        asked.append((text, user_id))
        if error:
            raise error
        return Answer(answer_text, "SELECT 1", [], "answered")

    app, client = FakeApp(), FakeClient()
    register(app, ask_fn)
    return app, client, asked


MENTION = {"type": "app_mention", "user": "U1", "text": "<@UBOT> how many users?", "ts": "1.1", "channel": "C1"}


def body(event_id="E1"):
    return {"event_id": event_id}


def test_mention_replies_in_the_thread_with_thinking_then_update():
    app, client, asked = setup()
    app.handlers["app_mention"](event=MENTION, body=body(), client=client)
    assert asked == [("how many users?", "U1")]
    (k1, post), (k2, upd) = client.calls
    assert (k1, k2) == ("post", "update")
    assert post["channel"] == "C1" and post["thread_ts"] == "1.1"
    assert upd["ts"] == "9.9" and upd["channel"] == "C1" and upd["blocks"]


def test_reply_stays_in_an_existing_thread():
    app, client, _ = setup()
    app.handlers["app_mention"](event={**MENTION, "thread_ts": "0.5"}, body=body(), client=client)
    assert client.calls[0][1]["thread_ts"] == "0.5"


def test_bot_authored_events_are_ignored():
    app, client, asked = setup()
    app.handlers["app_mention"](event={**MENTION, "bot_id": "B1"}, body=body(), client=client)
    assert asked == [] and client.calls == []


def test_repeated_event_id_is_answered_once():
    app, client, asked = setup()
    for _ in range(2):
        app.handlers["app_mention"](event=MENTION, body=body("E7"), client=client)
    assert len(asked) == 1


def test_mention_without_a_question_asks_for_one():
    app, client, asked = setup()
    app.handlers["app_mention"](event={**MENTION, "text": "<@UBOT>  "}, body=body(), client=client)
    assert asked == []
    assert client.calls[0][0] == "post" and "question" in client.calls[0][1]["text"].lower()


def test_channel_messages_and_edits_are_ignored_but_dms_are_handled():
    app, client, asked = setup()
    dm = {"type": "message", "channel_type": "im", "user": "U2", "text": "hi there", "ts": "2.2", "channel": "D1"}
    app.handlers["message"](event={**dm, "channel_type": "channel"}, body=body("E2"), client=client)
    app.handlers["message"](event={**dm, "subtype": "message_changed"}, body=body("E3"), client=client)
    assert asked == []
    app.handlers["message"](event=dm, body=body("E4"), client=client)
    assert asked == [("hi there", "U2")]


def test_failure_in_ask_updates_with_a_friendly_message_not_a_traceback():
    app, client, _ = setup(error=RuntimeError("password=hunter2"))
    app.handlers["app_mention"](event=MENTION, body=body(), client=client)
    kind, upd = client.calls[-1]
    assert kind == "update" and "hunter2" not in str(upd)
