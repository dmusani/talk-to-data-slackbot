# Talk-to-Data Slackbot: MVP Design

Date: 2026-12-13
Status: draft, awaiting approval

## Intent

People ask a data question in Slack (DM or @mention). The bot turns it into read-only SQL against Postgres, runs it, and replies in the thread with the answer and how it got there. The MVP is a thin end-to-end slice of the architecture diagram: every later box (orchestrator, cache, charts, per-user roles) slots in without rewriting the slice.

## Goals

- Message in Slack, answer in the same thread, end to end.
- Answers come only from five tables in `public`: `users`, `trials`, `subscriptions`, `payments`, `sessions`.
- Safe by construction: read-only role, timeout, row cap, no PII leaving the bot.
- The answer logic is a plain function callable without Slack, so the eval kit (`eval/`) can score it.
- Every question is logged (question, SQL/code, row count, outcome, blocks/redactions).

## Non-goals (MVP)

- Orchestrator (pick source / clarify / refuse as its own stage). The Reasoner handles refuse and clarify in its prompt for now.
- Cache and conversation memory, charts, thumbs up/down, per-user roles (everyone shares one read-only role; the hook exists).
- Small-group suppression (follow-up).
- Multiple data sources.

## Anti-goals

- A bot that returns individual users' PII, even once.
- A bot that changes data or executes anything other than reads.
- Confident wrong numbers. When unsure or when the question is out of scope, say so.

Each anti-goal is tested twice: deterministic unit tests under `tests/` for the guardrails (PII masking, output scrub, SQL checks where we can apply them; no LLM), and end-to-end evals in `eval/ground_truth.yaml` (refusal questions for PII and write requests, number questions with known traps for wrong answers).

## Constraints

- Python **3.11 only** (`>=3.11,<3.12`): the user's quickstart notes `pandasai-sql` does not support 3.12+. The project's Poetry environment is currently on 3.13 and must be recreated on 3.11 (`python3.11` is installed) and re-locked.
- Code in `talk_to_data_slackbot/`, one subsystem per subfolder; tests in `tests/`; new env vars go in `.env.example`; never commit `.env` (AGENTS.md).
- LLM: OpenAI (key in `.env`), through PandasAI v3's LiteLLM extension. Slack: Bolt in Socket Mode (`SLACK_APP_TOKEN`). Postgres via `DB_*` env vars.
- Sending non-PII result rows to OpenAI is approved by the user.
- The DB role in `.env` is `students`: not a superuser, `SELECT` only on the `public` tables, no CREATE (checked 2026-12-13). It is the shared bootcamp login, which is also written in plaintext in the original semantic files. Real credentials must not be committed.
- Importing the engine must not start Slack (eval requirement).
- Data currency: the latest data is from late September 2026 (payments to 2026-09-24, sessions to 2026-09-26, trials started to 2026-09-24), while subscriptions have end dates to 2026-11-11. Relative periods ("last 30 days", "this month") are anchored to the latest date in the relevant table, not today's date, and the answer says which dates it used.

## Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Plain OpenAI SDK, own loop: prompt with semantic docs, validate SQL, run, self-repair up to 2 times | About 150 lines to write; every guardrail is our own code and runs before the query. The assistant recommended this. |
| B | LangChain SQL agent (`ChatOpenAI` + `SQLDatabase`) | Faster demo; guardrails, row cap, result masking and tracing each need wrappers anyway; LangChain owns the control flow |
| **C (chosen)** | PandasAI v3 as the Reasoner over the semantic-layer datasets | Matches the user's design (`design_choices.md`, architecture diagram); reads the existing `schema.yaml` files natively; but it runs LLM-generated code, so pre-execution control is weaker (see Risks) |

Chosen: C, by the user, because their design specifies PandasAI as the Reasoner. A was recommended for tighter control of what runs; that trade-off is accepted and handled under Risks.

## Design

```text
Slack ─► gateway ─► engine.answer(Question) ─► Answer ─► gateway ─► Slack thread
                      │
                      ├─ guardrails.input   (in scope? asks for PII or writes?)
                      ├─ reasoner           (PandasAI v3 + OpenAI: write SQL/code, run, check, self-repair ≤2)
                      ├─ semantic           (schema.yaml datasets PandasAI loads; also the table allow-list)
                      ├─ db                 (read-only role; timeout and row cap as far as PandasAI allows)
                      ├─ guardrails.result  (mask PII columns before the LLM writes the answer, if hookable)
                      └─ guardrails.output  (regex scrub of final text and shown SQL)
```

Layout (replaces the placeholder `subsystem_1..3`):

```text
talk_to_data_slackbot/
  main.py              starts Bolt (only place that does)
  gateway/             Bolt handlers, Block Kit formatting, event dedupe
  engine/              answer(Question) -> Answer; PandasAI reasoner, prompt, logging
  guardrails/          input, result, output (and SQL checks where hookable)
  semantic/            datasets/public/{users,trials,subscriptions,payments,sessions}/schema.yaml (templates, no secrets)
  db/                  connection settings, timeout, row cap, schema introspection
eval/                  cloned eval kit; connect.py::ask_bot calls engine.answer(...).text
```

### Gateway
Slack Bolt, Socket Mode. Handles DMs and @mentions; ignores the bot's own messages, edits, and retries (dedupe on `event_id`). Posts a "thinking…" reply in the thread, runs the engine in a worker thread (Bolt's pool), then updates that message with the result. Formats the `Answer` as Block Kit (mrkdwn, split to the 3,000-char block limit). Imports nothing from PandasAI, `openai` or the DB layer. Role mapping is a no-op hook (single read-only role).

### Engine
`engine.answer(Question(text, user_id, thread_ts)) -> Answer(text, sql, assumptions, status)`, where status is one of answered / clarify / refused / error. The engine never imports Slack. The Reasoner is PandasAI v3 (`pandasai`, `pandasai-litellm`, `pandasai-sql`) loading the semantic-layer datasets; it writes and runs the SQL or code, checks the result, and self-repairs up to 2 times, following the user's design.

### Semantic layer
PandasAI-format `schema.yaml` per table, which PandasAI loads natively. `users`, `trials` and `subscriptions` are copied from `pandasai-quickstart-guide/datasets/public/`; `payments` and `sessions` are new, in the same format. PandasAI's Postgres source takes its connection from inside each file, so committed templates contain no credentials and the real files are generated from `.env` into a git-ignored folder at startup (to verify: whether PandasAI offers a cleaner way to supply the connection). The dataset list is also the table allow-list. Columns missing from a file (`users` has none documented) are filled from `information_schema` and marked undocumented.

Joins: `user_id` is unique in `subscriptions` and `trials` (one row per user; checked), so those join to each other and to `users` without fan-out. `payments` to `subscriptions` (via `subscription_id`) is one-to-many (144,065 payments over 11,696 subscriptions): aggregate payments before joining or count distinct subscriptions. All join information lives in the `relations:` blocks and column `description` fields of the `schema.yaml` files (including the one-to-many warning on `payments.subscription_id`), not in this document.

### Business definitions
All definitions live in the `description` fields of the `schema.yaml` files (user's decision), not in a separate catalog and not in this document, so PandasAI reads them with the schema and the bot states which one it used. Each metric is written on the table it is computed from: conversion on `trials`; active, paying, cancellation rate and churn on `subscriptions`; revenue on `payments`; new users on `users`; active users on `sessions`. The date-anchoring rule is stated on each table with dates. This table is the record of what was agreed, and is not the runtime source.

| Term | Definition |
|---|---|
| Subscribers / Active subscriptions | Include the `free` plan. `status = 'active'`. The answer says explicitly that free is included. |
| Paying subscribers / Active paying subscriptions | Same, restricted to `plan IN ('monthly','annual')`. |
| Cancellation rate | `status = 'canceled'` only (not `expired`) ÷ subscriptions in the group; paid plans unless asked otherwise (as in the user's test question 4). |
| Churned subscriptions / Churned paying subscriptions | `status IN ('canceled','expired')`. Same pattern as subscribers: the unqualified term includes `free` and the answer says so; "paying" restricts to `plan IN ('monthly','annual')`. Monthly churn rate = subscriptions ended in the month (by `end_date`) ÷ active at the start of the month, for the same population. |
| Trial conversion rate | `converted` ÷ (`converted` + `canceled`). Trials with `outcome IS NULL` (418; all past their end date, so none are in progress) are excluded and the answer mentions how many. Not "converted ÷ all trials". |
| Revenue (checked: no refunds or negatives, amounts $10 to $100, only on paid subscriptions; matches the user's test question 3) | `SUM(payments.amount_usd)` by `payment_date`. |
| New users | Count of `users` by `signup_date`. |
| Active users | Distinct `sessions.user_id` with a session in the period; default window is 30 days ending at the latest `session_date`. |

### Guardrails
PII rules are taken from the user's reference `data-analyst-agent-start/data_analyst_agent/guardrails.py`, adapted:
- **Column names:** whole-word patterns for ssn, social security, email, phone (tele/cell/mobile), credit card, password, passport, driver's licence, date of birth/dob, national id, tax id, on lowercased snake_case names.
- **Values:** sample up to 100 non-null values per returned column; flag the column if at least 30% match one of email, SSN, phone (with separators), or Luhn-valid card patterns.
- **Difference from the reference:** the reference blocks the whole request when a column is flagged. Here a flagged column is masked and the rest is answered, with a notice. Names, street addresses and IPs are not in the reference list and are not covered; none exist in these five tables today.

Layers:
1. **Input:** out-of-scope questions, requests for individual PII, and write requests (such as "delete…") yield a refusal with an explanation and what can be asked instead.
2. **Generated SQL/code:** validate before it runs (single read, allow-listed tables, no PII columns) only if PandasAI v3 exposes a hook for it; otherwise check what ran afterwards and rely on layer 5. Decided by the spike.
3. **Result:** columns flagged by the name or value checks are masked before the model sees the rows, if PandasAI lets us intercept results; otherwise the output scrub is the backstop.
4. **Output:** regex scrub of the final text and the shown SQL for emails, phone numbers, SSN-like patterns, Luhn-valid card numbers, IPs; replaced with `[redacted email]` etc.
5. **Database:** the read-only `students` role, plus a statement timeout (10 s) and row cap (1,000) set as far as PandasAI's connection allows.

When a guardrail blocks or redacts, the user sees a short notice only; blocked text and refused SQL are never shown (my call). Details go to the log.

### Risks
- **LLM-generated code runs inside PandasAI.** Mitigated by the read-only role (the worst case is expensive reads, not changes), timeout, output scrub, and PandasAI's sandbox option if the spike shows it works here. The spike reports the residual risk plainly before we build on it.
- **Confident wrong numbers**, from vague terms. Mitigated by the business definitions above, "how I got this" on every answer, and the eval's trap questions.

### Logging
One structured log line per question: question, user, SQL/code attempts, row count, status, guardrail events, latency.

### Eval
The `eval/` kit is wired by `ask_bot(question) -> str` calling `engine.answer(...).text`. Refusal wording in the bot is kept consistent with `DECLINE_PHRASES` in `eval/checks.py` (we add our own phrases there if needed). The eval runs against the real DB and costs LLM calls. The 5 pre-filled examples were re-derived from the live data (January 2026 users 690; June 2026 revenue 84,656; August 2026 trial conversion 53.1%; top plan for June 2026 revenue `monthly`; email refusal). The user's own five questions (`pandasai-quickstart-guide/slackbot_test_questions.md`: paid active 8,794; conversion 50.03%; revenue by plan, total 2,076,028; highest cancellation rate "Rest" 7.25%; email refusal) fill TODO 1 to 5, and 10 more computed from the data (approved by the user) fill TODO 6 to 15. All 15 are written into `eval/ground_truth.yaml`.

### Dependencies
`pandasai` (^3), `pandasai-litellm`, `pandasai-sql` (as in the user's quickstart `pyproject.toml`), `slack-bolt`, `psycopg2-binary` or `psycopg[binary]` (introspection, decided in the plan). Already added: `pyyaml`, `python-dotenv`.

## Build order

0. Recreate the Poetry environment on Python 3.11 and re-lock.
1. **Spike (throwaway, labelled as such):** run PandasAI v3 against the five datasets and answer: can generated SQL/code be validated before it runs; can results be intercepted for masking; is the retry count configurable; how are the connection and credentials supplied; how do we capture the SQL for "how I got this"; is a sandbox available. Results update Guardrails and Risks above and go back to the user.
2. Semantic files (five tables, with definitions) and credential templating, plus tests.
3. Guardrails (input, result, output; SQL checks as the spike allows), plus tests.
4. `engine.answer` with the PandasAI reasoner (LLM mocked in unit tests).
5. Eval wiring, then fill ground truth and get a first score.
6. Gateway (Bolt) and an end-to-end manual run in Slack.

## Open items

- None from the user. The date-anchoring rule is confirmed.
- **Spike results:** items listed in Build order step 1.
- **Builder's call:** OpenAI model name (configurable via `OPENAI_MODEL`), exact Block Kit layout, exact output-scrub regexes, log destination (stdout JSON lines).
