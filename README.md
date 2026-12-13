# talk-to-data-slackbot

Slack bot that answers data questions from Postgres using PandasAI v3.
See `PROJECT_CONTEXT.md` and `docs/superpowers/specs/` for the design.

## Setup
Python 3.11 only (`pandasai-sql` does not support 3.12+).
```bash
poetry env use python3.11
poetry install
cp .env.example .env   # then fill in values
```

## Run
```bash
poetry run talk-to-data-slackbot
# or
poetry run python -m talk_to_data_slackbot.main
```

## Test
```bash
poetry run pytest
```

## Eval
```bash
poetry run python eval/run_eval.py
```

## Slack app requirements
Socket Mode on, bot scopes `app_mentions:read`, `chat:write`, `im:history`, `im:read`, and event subscriptions `app_mention` and `message.im`.

## Safety model and known limits
- The database role is read-only, with a 10 s statement timeout and a 100,000-row limit (over the limit is rejected, never truncated).
- Generated SQL is checked (single SELECT, allow-listed tables, PII columns only inside COUNT). Generated Python is checked by an AST **denylist**, and replies are scrubbed for PII and secrets.
- The code guard is a denylist, so it blocks known routes, not every possible one. Keep the bot in a trusted channel and run it with only the environment variables it needs.
- Recommended first follow-up: run generated code in the PandasAI Docker sandbox.
- Per-user rate limit: 15 questions a minute (`RATE_LIMIT_PER_MINUTE`). PII in the logged question is masked.
- Not yet built: the Docker sandbox, and tighter checks for indirect PII phrasings.
