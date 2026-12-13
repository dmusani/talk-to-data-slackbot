"""Entry point: start the Slack bot (Socket Mode). Importing this module starts nothing."""
from __future__ import annotations

import os

from dotenv import load_dotenv


def main() -> None:
    load_dotenv()
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler

    from talk_to_data_slackbot.engine.api import ask
    from talk_to_data_slackbot.gateway.handlers import register

    app = App(token=os.environ["SLACK_BOT_TOKEN"], signing_secret=os.environ.get("SLACK_SIGNING_SECRET"))
    register(app, ask)
    print("talk-to-data-slackbot started (Socket Mode)")
    SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"]).start()


if __name__ == "__main__":
    main()
