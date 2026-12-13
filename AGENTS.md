# AGENTS.md

Cursor development rules for talk-to-data-slackbot.

- Python 3.11+, managed with Poetry.
- Keep code in `talk_to_data_slackbot/`; one subsystem per subfolder.
- Never commit `.env`; add new variables to `.env.example`.
- Add tests under `tests/`.
