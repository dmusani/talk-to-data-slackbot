"""The one place the eval touches the bot.

run_eval.py calls ask_bot() once per question and checks what it returns.
"""
from talk_to_data_slackbot.engine.api import ask


def ask_bot(question: str) -> str:
    return ask(question, user_id="eval").text
