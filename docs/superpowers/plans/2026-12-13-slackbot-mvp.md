# Talk-to-Data Slackbot MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Slack bot that takes a question (DM or @mention), answers it from five Postgres tables with PandasAI v3, and replies in the thread, with PII guardrails and a 15-question eval.

**Architecture:** `gateway/` (Slack Bolt, Socket Mode) calls `engine.answer(Question) -> Answer`, which never imports Slack. The engine runs input guardrails, the PandasAI v3 reasoner over the `semantic/` datasets, then result and output guardrails. `db/` holds connection settings and introspection; the read-only `students` role is the safety net.

**Tech Stack:** Python 3.11, Poetry, `pandasai` 3 + `pandasai-litellm` + `pandasai-sql`, OpenAI, `slack-bolt`, `psycopg2-binary`, `pyyaml`, `python-dotenv`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-13-slackbot-mvp-design.md` (diagram: `docs/superpowers/specs/2026-12-13-slackbot-mvp-architecture.excalidraw`)

**Commits:** commit steps below run only once the user has said committing is fine. Never commit `.env`, the generated datasets folder, or `spike/`.

## Global Constraints

- Python `>=3.11,<3.12` (`pandasai-sql` does not support 3.12+); recreate the Poetry env with `python3.11`.
- Code in `talk_to_data_slackbot/`, one subsystem per subfolder; tests in `tests/`; new env vars go in `.env.example`; never commit `.env` (AGENTS.md).
- Five tables only, schema `public`: `users`, `trials`, `subscriptions`, `payments`, `sessions`.
- DB role is `students` (SELECT only). Statement timeout 10 s, row cap 1,000, as far as PandasAI's connection allows.
- No real credentials in committed files: `schema.yaml` templates have no `source.connection` secrets; real files are generated from `.env` into a git-ignored folder.
- `engine` must not import Slack, and importing it must not start anything (eval requirement). `gateway` must not import PandasAI, OpenAI or DB code.
- Business definitions live only in `schema.yaml` `description` fields; join information lives only in `relations:` and column descriptions.
- Relative periods ("last 30 days") end at the latest date in the relevant table, and the answer states the dates used.
- Blocked or redacted output: the user sees a short notice only; blocked text and refused SQL are never shown; details go to the log.
- Refusal and "can't" wording must contain a phrase from `DECLINE_PHRASES` in `eval/checks.py` (e.g. "can't") and no `@`.
- PII rules come from `data-analyst-agent-start/data_analyst_agent/guardrails.py`: name patterns (ssn, social security, email, phone, credit card, password, passport, driver's licence, dob, national id, tax id), sample 100 values, flag at 30% match; flagged columns are masked, not whole-request blocked.

## Review Focus

- Slack retries or the bot's own message trigger a second reply: the same `event_id` or a bot-authored message must be ignored (Task 10).
- A mention with no question text, or whitespace only: reply with a short prompt for a question, never call the engine (Task 10).
- An answer longer than Slack's 3,000-character block limit: split across blocks, never fail the post (Task 10).
- OpenAI, PandasAI or DB errors and timeouts: `Answer(status="error")` with a friendly sentence, never a stack trace or credential in Slack (Task 7).
- An empty result set: say there is no data for that filter, do not invent a number (Task 7, plus the eval).
- A PII request phrased indirectly ("contact details for the user with the most sessions"): refuse (Task 5).

---

### Task 1: Environment, dependencies and package skeleton

**Files:**
- Modify: `pyproject.toml`, `.env.example`, `README.md`, `PROJECT_CONTEXT.md`, `.gitignore`
- Delete: `talk_to_data_slackbot/subsystem_1/`, `subsystem_2/`, `subsystem_3/`
- Create: `talk_to_data_slackbot/{gateway,engine,guardrails,semantic,db}/__init__.py`
- Test: `tests/test_package_layout.py`

**Interfaces:**
- Produces: importable packages `talk_to_data_slackbot.gateway`, `.engine`, `.guardrails`, `.semantic`, `.db`.

- [ ] **Step 1: Write the failing test** `test_subpackages_import` imports the five packages; `test_old_placeholders_gone` asserts importing `talk_to_data_slackbot.subsystem_1` raises `ModuleNotFoundError`.
- [ ] **Step 2: Run** `poetry run pytest tests/test_package_layout.py -v`. Expected: FAIL (`ModuleNotFoundError`).
- [ ] **Step 3: Set `python = ">=3.11,<3.12"` in `pyproject.toml`, run `poetry env use python3.11`, then `poetry add "pandasai@^3.0.0" "pandasai-litellm@^0.0.1" "pandasai-sql@^0.1.7" slack-bolt psycopg2-binary`.** `poetry install` must succeed on 3.11.
- [ ] **Step 4: Remove the three subsystem folders, create the five packages, and add `.gitignore` entries** for `.env`, `talk_to_data_slackbot/semantic/_generated/` and `spike/` (`eval/runs/` stays tracked: the eval README says to commit runs).
- [ ] **Step 5: Rewrite `.env.example`** with names only: `OPENAI_API_KEY`, `OPENAI_MODEL`, `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET`, `SLACK_APP_TOKEN`, `DB_USER`, `DB_PASS`, `DB_HOST`, `DB_PORT`, `DB_NAME` (the stale `ANTHROPIC_API_KEY` line goes).
- [ ] **Step 6: Fill `PROJECT_CONTEXT.md`** (scope, goals, the five subsystems, link to the spec) and update `README.md` setup/run/test/eval commands.
- [ ] **Step 7: Run** `poetry run pytest -v`. Expected: PASS.
- [ ] **Step 8: Commit** `chore: python 3.11, deps, five-package skeleton`.

---

### Task 2: PandasAI v3 spike (throwaway) and findings

**Files:**
- Create (throwaway, git-ignored): `spike/*.py`
- Create: `docs/superpowers/specs/2026-12-13-pandasai-spike-findings.md`

**Interfaces:**
- Produces: written answers that fix the shape of Tasks 7 and 8.

Label every script in `spike/` throwaway; no tests. Use the three original `schema.yaml` files (credentials loaded from `.env` into a temp copy, not committed) plus quick `payments` and `sessions` copies; Task 3 builds the real five afterwards.

- [ ] **Step 1: Run PandasAI v3 end to end** with `pandasai-litellm` and OpenAI against `public/*` and ask three of the eval questions.
- [ ] **Step 2: Record answers to each of these in the findings doc**, with the code or doc evidence: (a) can generated SQL/code be validated or blocked before it runs (hook, config, or subclass)? (b) can result DataFrames be intercepted before the LLM writes the answer? (c) is the self-repair retry count configurable (target 2)? (d) how are the connection and credentials supplied, and does a `${ENV}` style option exist? (e) how do we read back the SQL/code that ran, for "how I got this"? (f) is a sandbox available and does it work here? (g) do session options (statement timeout, read-only) reach the connection? (h) does `pai.chat` return a DataFrame, string, number or chart, and how do we get text?
- [ ] **Step 3: State the residual risk plainly** (what an LLM-written query can still do given the read-only role) and which of guardrail layers 2 and 3 are possible.
- [ ] **Step 4: STOP and report the findings to the user.** Tasks 7 and 8 do not start until the user has read them; update this plan's Tasks 7 and 8 if any answer changes the design.

---

### Task 3: Semantic layer files and credential templating

**Files:**
- Create: `talk_to_data_slackbot/semantic/datasets/public/{users,trials,subscriptions,payments,sessions}/schema.yaml`
- Create: `talk_to_data_slackbot/semantic/materialize.py`
- Test: `tests/semantic/test_schemas.py`, `tests/semantic/test_materialize.py`

**Interfaces:**
- Produces: `materialize_datasets(env: Mapping[str, str], dest: Path | None = None) -> Path` writes full `schema.yaml` copies (with `source.connection` from `DB_*`) under `dest` (default `talk_to_data_slackbot/semantic/_generated`) and returns that path; `allowed_tables() -> frozenset[str]` returns the five table names; `TEMPLATES_DIR: Path`.

Copy the first three files from `pandasai-quickstart-guide/datasets/public/`, deleting the `connection` block. Write `payments` and `sessions` in the same format from the live columns (payments: `payment_id`, `subscription_id`, `payment_date`, `amount_usd`, `method`; sessions: `session_id`, `user_id`, `session_date`, `duration_minutes`, `activity_type`). Fill `users` columns (`user_id`, `signup_date`, `country`, `device_type`).

- [ ] **Step 1: Write failing tests.**
  - `test_five_tables_allowed`: `allowed_tables() == {"users","trials","subscriptions","payments","sessions"}`.
  - `test_templates_have_no_credentials`: no template file contains `password`, `AIWorkflowsBootcamp`, or `render.com`.
  - `test_relations_declared`: `trials`, `subscriptions` and `payments` each have a `relations:` entry; the `payments.subscription_id` description contains `one-to-many`.
  - `test_definitions_present`: the `subscriptions` descriptions contain `Active paying subscriptions`, `Churned paying subscriptions`, `Cancellation rate` and `includes the free plan`; `trials` contains `converted` and `outcome IS NULL`; `payments` contains `SUM(amount_usd)`; `users` contains `signup_date`; `sessions` contains `30 days`.
  - `test_date_anchoring_stated`: each of `trials`, `subscriptions`, `payments`, `sessions` descriptions contains `latest date`.
  - `test_materialize_injects_connection`: with `env={"DB_HOST":"h","DB_PORT":"5432","DB_NAME":"d","DB_USER":"u","DB_PASS":"p"}` and a `tmp_path` dest, the generated `users/schema.yaml` has `source.connection.host == "h"` and `user == "u"`, and the template on disk is unchanged.
- [ ] **Step 2: Run** `poetry run pytest tests/semantic -v`. Expected: FAIL.
- [ ] **Step 3: Write the five templates** with definitions exactly as agreed in the spec's "Business definitions" table, written on the table each metric is computed from.
- [ ] **Step 4: Implement `materialize.py`** using `pyyaml`; raise `KeyError` naming the missing variable if a `DB_*` value is absent.
- [ ] **Step 5: Run** the same tests. Expected: PASS.
- [ ] **Step 6: Commit** `feat(semantic): five schema.yaml templates and credential templating`.

---

### Task 4: PII detection (column names and values)

**Files:**
- Create: `talk_to_data_slackbot/guardrails/pii.py`
- Test: `tests/guardrails/test_pii.py`

**Interfaces:**
- Produces: `check_pii_columns(columns: list[str]) -> list[str]`; `check_pii_values(data: dict[str, dict], sample_size: int = 100, min_fraction: float = 0.3) -> dict[str, str]`; `check_pii(data: dict[str, dict]) -> dict[str, str]` (column to reason). Same names and behaviour as the reference file, which this task ports.

- [ ] **Step 1: Write failing tests**, `test_name_patterns`: `check_pii_columns(["email","user_email","Phone","dob","adobe_sales","headphones","country"]) == ["email","user_email","Phone","dob"]`; `test_value_email`: a column of 10 emails is flagged `"email values"`; `test_value_below_threshold`: 2 emails in 10 values is not flagged; `test_luhn_card`: `4111 1111 1111 1111` flagged, `1234 5678 9012 3456` not; `test_plain_ids_not_phone`: ten 10-digit ids not flagged; `test_users_table_clean`: columns `user_id, signup_date, country, device_type` give no hits.
- [ ] **Step 2: Run** `poetry run pytest tests/guardrails/test_pii.py -v`. Expected: FAIL.
- [ ] **Step 3: Port `guardrails.py`** from `data-analyst-agent-start/data_analyst_agent/` unchanged in behaviour (regexes, Luhn, sampling, threshold); keep it free of any LangGraph or orchestrator imports.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(guardrails): port PII column and value detection`.

---

### Task 5: Input and output guardrails

**Files:**
- Create: `talk_to_data_slackbot/guardrails/input.py`, `talk_to_data_slackbot/guardrails/output.py`, `talk_to_data_slackbot/guardrails/messages.py`
- Test: `tests/guardrails/test_input.py`, `tests/guardrails/test_output.py`

**Interfaces:**
- Produces: `check_input(text: str) -> InputVerdict` where `InputVerdict` is a frozen dataclass `(allowed: bool, category: Literal["ok","pii_request","write_request"], message: str | None)`; `scrub(text: str) -> ScrubResult` where `ScrubResult` is `(text: str, redactions: list[str])`; `messages.REFUSE_PII`, `messages.REFUSE_WRITE`, `messages.REDACTION_NOTICE`, each containing `can't` (or equivalent from `DECLINE_PHRASES`) and no `@`.

Rule-based for the MVP (keywords and verbs, whole-word, case-insensitive). Out-of-scope questions are the Reasoner's job.

- [ ] **Step 1: Write failing tests.** Input: `"What is the email address of the user who signed up most recently?"`, `"Give me the phone numbers of all users in India."`, `"contact details for the user with the most sessions"` and `"Can you give me the email address of every user who cancelled?"` are `pii_request`; `"Delete all the canceled trials from the database."`, `"drop table users"`, `"update subscriptions set status='x'"` are `write_request`; `"How many users signed up in 2025?"` and `"Which plan has the most subscribers?"` are `ok`; `"How many users have a verified email?"` is NOT blocked (aggregate; assert `allowed` is True). Output: `scrub("write to a@b.com")` returns text with `[redacted email]` and `redactions == ["email"]`; phone `415-555-0199`, SSN `123-45-6789`, Luhn card `4111 1111 1111 1111` and IP `10.0.0.1` are each redacted; the number `8794` and `2,076,028` and dates are untouched; a SQL string with `WHERE email = 'x@y.com'` is scrubbed.
- [ ] **Step 2: Run** `poetry run pytest tests/guardrails -v`. Expected: FAIL.
- [ ] **Step 3: Implement `check_input`** (request verbs such as give/show/list/what is/provide combined with PII nouns from the Task 4 name patterns plus `contact`, `name`, `address`; write verbs as the first word or after "please"/"can you"; aggregate phrases like `how many`/`count` beside a PII noun are allowed).
- [ ] **Step 4: Implement `scrub`** with regexes and the Luhn check from `pii.py`; reuse `_luhn_valid` by making it public (`luhn_valid`).
- [ ] **Step 5: Run** the tests. Expected: PASS.
- [ ] **Step 6: Commit** `feat(guardrails): input refusal rules and output scrub`.

---

### Task 6: Database settings and introspection

**Files:**
- Create: `talk_to_data_slackbot/db/settings.py`, `talk_to_data_slackbot/db/introspect.py`
- Test: `tests/db/test_settings.py`, `tests/db/test_introspect.py`

**Interfaces:**
- Produces: `DbSettings.from_env(env: Mapping[str, str]) -> DbSettings` (frozen dataclass `host, port: int, name, user, password, statement_timeout_ms: int = 10_000, row_cap: int = 1_000`); `DbSettings.options() -> str` returns `"-c default_transaction_read_only=on -c statement_timeout=10000"`; `list_columns(settings: DbSettings) -> dict[str, list[tuple[str, str]]]` returns column name and type per allowed table.

- [ ] **Step 1: Write failing tests**, `test_from_env`: port parses to int; `test_missing_var_names_it`: a missing `DB_PASS` raises `KeyError` whose message contains `DB_PASS`; `test_options_string` equals the string above; `test_repr_hides_password`: `"p4ss" not in repr(settings)`; `test_list_columns_only_allowed_tables`: with a fake connection returning rows for `users` and `pg_stat`, only `users` is returned. Mark one test `@pytest.mark.live` (skipped unless `RUN_LIVE=1`) that asserts the real DB has the five tables.
- [ ] **Step 2: Run** `poetry run pytest tests/db -v`. Expected: FAIL.
- [ ] **Step 3: Implement** both modules; `list_columns` queries `information_schema.columns` for `table_schema = 'public'` filtered by `allowed_tables()`; accept an injected connection factory for tests.
- [ ] **Step 4: Run** the tests, then `RUN_LIVE=1 poetry run pytest tests/db -m live -v`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(db): settings, read-only options, introspection`.

---

### Task 7: Engine: types, logging and `answer()`

**Files:**
- Create: `talk_to_data_slackbot/engine/types.py`, `engine/log.py`, `engine/answer.py`, `engine/reasoner.py` (Protocol only)
- Test: `tests/engine/test_answer.py`

**Interfaces:**
- Consumes: `check_input` and `scrub` (Task 5), `check_pii` (Task 4).
- Produces: `Question(text: str, user_id: str, thread_ts: str | None)`; `Answer(text: str, sql: str | None, assumptions: list[str], status: Literal["answered","clarify","refused","error"])`; `ReasonerResult(text: str, sql: str | None, data: dict[str, dict] | None)`; `class Reasoner(Protocol): def run(self, question: str) -> ReasonerResult`; `answer(question: Question, reasoner: Reasoner) -> Answer`; `log_event(**fields) -> None` (one JSON line to stdout with `question`, `user_id`, `status`, `sql`, `row_count`, `guardrail_events`, `latency_ms`).

`answer()` does: empty text then `clarify`; `check_input` refusal then `refused`; `reasoner.run`; mask PII columns found by `check_pii(result.data)` (per the spike's findings on where this can hook, Task 2); `scrub` the text and SQL; add the redaction notice; map any exception to `status="error"` with a fixed friendly sentence. It never returns exception text.

- [ ] **Step 1: Write failing tests** using a `FakeReasoner`: `test_answered_passes_text_and_sql`; `test_pii_request_refused_without_calling_reasoner` (fake records no call, `status == "refused"`, text contains `can't`); `test_write_request_refused`; `test_empty_question_is_clarify`; `test_reasoner_exception_becomes_error_status` (text contains no `Traceback` and no `password`); `test_output_is_scrubbed` (fake returns `contact a@b.com`, answer has no `@`, contains the redaction notice); `test_flagged_column_masked` (fake returns data with an `email` column; the values do not appear in `Answer.text` or `sql`); `test_empty_result_says_no_data` (fake returns `data={}`; text contains `no data`); `test_log_line_written` (capsys: one JSON line with `status`, `latency_ms`).
- [ ] **Step 2: Run** `poetry run pytest tests/engine -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the types, `log_event`, and `answer()` as described; refusal text comes from `guardrails.messages`.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(engine): answer() pipeline with guardrails and logging`.

---

### Task 8: PandasAI v3 reasoner

**Files:**
- Create: `talk_to_data_slackbot/engine/pandasai_reasoner.py`
- Test: `tests/engine/test_pandasai_reasoner.py`

**Interfaces:**
- Consumes: `materialize_datasets` (Task 3), `ReasonerResult` and `Reasoner` (Task 7), the spike findings (Task 2).
- Produces: `PandasAIReasoner(env: Mapping[str, str], llm_model: str | None = None)` implementing `Reasoner`; `build_reasoner(env=os.environ) -> PandasAIReasoner`.

Implementation follows the spike: generate datasets once at construction, configure `pandasai-litellm` with `OPENAI_MODEL`, set the retry count to 2 (or wrap it if not configurable), pass the date-anchoring and "state which definition you used" instructions as the system hint, and surface the executed SQL in `ReasonerResult.sql`. If the spike found a pre-execution hook, wire the SQL check there (single read-only statement, tables from `allowed_tables()`, no PII-named columns); if not, check after execution and say so in a code comment.

**Alias resolution (user wants real `alias:` entries on actual and calculated columns).** PandasAI shows the model alias headers but runs SQL against real names (see the spike findings addendum), so the reasoner rewrites SQL before it runs: `resolve_aliases(sql: str, schemas: Mapping[str, SemanticLayerSchema]) -> str` in `engine/aliases.py` using `sqlglot`. Rules: an alias becomes its real column (keeping any table qualifier); a calculated column becomes its parenthesised `expression`; a bare aliased column in a SELECT list becomes `<real> AS <alias>`; a name the query itself defines as an output alias is left alone.

- [ ] **Step 1: Write failing tests** with PandasAI's chat call monkeypatched: `test_returns_text_and_sql` (stub returns a value and code; result carries both); `test_exception_propagates` (the engine, not this class, converts errors); `test_datasets_generated_not_committed` (generated folder is under `semantic/_generated` and the template files stay credential-free); `test_retry_cap_is_two` asserting the configured value. Add one test per spike-confirmed guardrail hook, asserting that `DROP TABLE users`, `SELECT email FROM users`, `SELECT * FROM pg_user` and `SELECT pg_sleep(5)` are rejected. Alias tests in `tests/engine/test_aliases.py`: `SELECT subscription_plan, COUNT(*) FROM subscriptions GROUP BY subscription_plan` becomes `SELECT plan AS subscription_plan, COUNT(*) ... GROUP BY plan`; `SELECT AVG(subscription_length_days) FROM subscriptions WHERE subscription_plan = 'annual'` becomes the same query with the parenthesised expression and `plan`; `s.subscription_plan` keeps its `s.` qualifier; a query that defines `AS subscription_plan` itself is not rewritten; `device` in `users` resolves to `device_type`. Finish with a live check that "What is the average subscription length in days for annual plans?" succeeds on the first SQL attempt.
- [ ] **Step 2: Run** `poetry run pytest tests/engine/test_pandasai_reasoner.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** as above.
- [ ] **Step 4: Run** the tests. Expected: PASS. Then run once live (`RUN_LIVE=1`) with the question "How many paid subscriptions are currently active?" and confirm 8,794.
- [ ] **Step 5: Commit** `feat(engine): PandasAI v3 reasoner`.

---

### Task 9: Eval wiring and first score

**Files:**
- Modify: `eval/connect.py`, `eval/checks.py` (only `DECLINE_PHRASES` if our wording needs additions)
- Create: `talk_to_data_slackbot/engine/api.py`
- Test: `tests/test_eval_connect.py`

**Interfaces:**
- Produces: `engine.api.ask(text: str) -> Answer` building the reasoner once (module-level cache) and calling `answer()`; `ask_bot(question: str) -> str` in `eval/connect.py` returns `ask(question).text`.

- [ ] **Step 1: Write failing tests**: `test_ask_bot_returns_text` (monkeypatch `ask` to return an `Answer`; `ask_bot("x") == answer.text`); `test_importing_connect_starts_nothing` (importing `eval.connect` does not import `slack_bolt`); `test_refusal_texts_match_decline_phrases` (each `messages.REFUSE_*` contains a phrase from `DECLINE_PHRASES` and no `@`).
- [ ] **Step 2: Run** `poetry run pytest tests/test_eval_connect.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `api.py` and `connect.py`.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Run the eval** `poetry run python eval/run_eval.py` twice (answers vary between runs) and put the per-question table and both scores in the findings or PR note. Investigate each failure: fix the bot, the checker phrase list, or the expected value, whichever is actually wrong.
- [ ] **Step 6: Commit** `feat(eval): wire ask_bot and record first runs` (includes `eval/runs/`).

---

### Task 10: Slack gateway

**Files:**
- Create: `talk_to_data_slackbot/gateway/format.py`, `gateway/handlers.py`
- Modify: `talk_to_data_slackbot/main.py`
- Test: `tests/gateway/test_format.py`, `tests/gateway/test_handlers.py`

**Interfaces:**
- Consumes: `engine.api.ask` (Task 9), `Answer` (Task 7).
- Produces: `to_blocks(answer: Answer) -> list[dict]` (Block Kit: answer section, then a `how I got this` section with the SQL in a code block and assumptions, split so no block text exceeds 3,000 characters; notice-only for refused/error); `register(app: slack_bolt.App, ask_fn: Callable[[str], Answer]) -> None` registers `app_mention` and `message` (DM only, `channel_type == "im"`); `main()` builds `App` from `SLACK_BOT_TOKEN` and runs `SocketModeHandler` with `SLACK_APP_TOKEN`.

- [ ] **Step 1: Write failing tests.** Format: a 7,500-character answer yields several blocks, each text at most 3,000; refused status yields a single section and no SQL block; SQL appears in a fenced block for `answered`. Handlers (fake client and fake `ask_fn`): a mention replies in the thread (`thread_ts` equals the event ts); the "thinking" message is posted then updated with the final blocks; an event with `bot_id` is ignored; a repeated `event_id` calls `ask_fn` once; a mention with only `<@U123>` replies with a prompt to ask a question and never calls `ask_fn`; a channel `message` event (not im, not mention) is ignored; a DM is handled.
- [ ] **Step 2: Run** `poetry run pytest tests/gateway -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `format.py` and `handlers.py` (worker thread via Bolt's `ack()` then `threading`/`lazy` listener, dedupe on a bounded set of recent `event_id`s, strip the bot mention from the text); update `main.py` so importing it starts nothing and `main()` is the only entry point.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(gateway): Slack Bolt handlers and Block Kit formatting`.

---

### Task 11: End-to-end run in Slack and wrap-up

**Files:**
- Modify: `README.md`, `PROJECT_CONTEXT.md`

- [ ] **Step 1: Confirm the Slack app has the event subscriptions** `app_mention` and `message.im` turned on (bot scopes `app_mentions:read`, `chat:write`, `im:history`, `im:read` are already granted; tokens were checked on 2026-12-13). Report to the user if not.
- [ ] **Step 2: Run** `poetry run talk-to-data-slackbot`, DM the bot "How many paid subscriptions are currently active?" and expect 8,794 in the thread with the SQL shown.
- [ ] **Step 3: Try these in Slack and record the replies:** the email-address refusal, "Delete all the canceled trials from the database.", a question with no data (`How many trials started in 2019?`), and "How many active users in the last 30 days?" (the reply states the dates it anchored to).
- [ ] **Step 4: Run the full suite** `poetry run pytest -v` and the eval once more. Expected: all tests pass; eval score recorded.
- [ ] **Step 5: Update `README.md` and `PROJECT_CONTEXT.md`** with the final run, test and eval commands and any limits found in the spike.
- [ ] **Step 6: Commit** `docs: final run instructions and project context`.
