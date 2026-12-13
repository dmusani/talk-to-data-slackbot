# Project Context

## Scope
A Slack bot that answers data questions asked in a DM or @mention. It turns the question into read-only SQL against a Postgres database (five tables: users, trials, subscriptions, payments, sessions) using PandasAI v3, and replies in the Slack thread with the answer and how it got there.

## Goals
- Message in Slack, answer in the same thread, end to end.
- Safe by construction: read-only role, timeout, row cap, no PII leaving the bot.
- Answer logic callable without Slack, so the eval kit in `eval/` can score it.
- Every question logged.

Design: `docs/superpowers/specs/2026-12-13-slackbot-mvp-design.md`
Plan: `docs/superpowers/plans/2026-12-13-slackbot-mvp.md`

## Subsystems
- `gateway/`: Slack Bolt handlers (Socket Mode), Block Kit formatting, event dedupe.
- `engine/`: `answer()` pipeline, PandasAI reasoner, logging.
- `guardrails/`: input checks, PII detection, output scrub.
- `semantic/`: the five `schema.yaml` datasets with business definitions and joins.
- `db/`: connection settings, read-only options, schema introspection.

## Commands
- Run: `poetry run talk-to-data-slackbot`
- Test: `poetry run pytest` (live tests: `RUN_LIVE=1 poetry run pytest`)
- Eval: `poetry run python eval/run_eval.py` (last run 25 of 25)

## Limits and follow-ups
- Code guard is an AST denylist; Docker sandbox is the recommended next step.
- Row limit is 100,000 and rejects (it does not truncate).
- Data ends around late September 2026; relative dates anchor to the latest date in the data.
- Per-user rate limit is 15 questions a minute (`RATE_LIMIT_PER_MINUTE`); the logged question has PII masked.
- Deferred: indirect PII phrasings.
