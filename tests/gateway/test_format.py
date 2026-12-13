from talk_to_data_slackbot.engine.types import Answer
from talk_to_data_slackbot.gateway.format import to_blocks


def texts(blocks):
    return [b["text"]["text"] for b in blocks]


def test_long_answer_is_split_under_the_block_limit():
    blocks = to_blocks(Answer("x" * 100 + "\n" + "y" * 7400, None, [], "answered"))
    assert len(blocks) >= 3
    assert all(len(t) <= 3000 for t in texts(blocks))
    assert "".join(t.replace("\n", "") for t in texts(blocks)) == "x" * 100 + "y" * 7400


def test_answered_shows_sql_in_a_code_block_and_assumptions():
    blocks = to_blocks(Answer("There are 8,794.", "SELECT 1", ["Free plan excluded"], "answered"))
    joined = "\n".join(texts(blocks))
    assert "There are 8,794." in joined
    assert "```SELECT 1```" in joined and "How I got this" in joined
    assert "Free plan excluded" in joined


def test_refused_is_a_single_plain_section():
    blocks = to_blocks(Answer("I can't share that.", None, [], "refused"))
    assert len(blocks) == 1 and "```" not in texts(blocks)[0]


def test_very_long_sql_is_split_too():
    blocks = to_blocks(Answer("ok", "SELECT " + "a, " * 2000 + "b", [], "answered"))
    assert all(len(t) <= 3000 for t in texts(blocks))
