# PandasAI v3 Spike Findings

Date: 2026-12-13
Versions: `pandasai` 3.0.0, `pandasai-litellm` 0.0.1, `pandasai-sql` 0.1.7, Python 3.11, model `gpt-4.1-mini`.
Method: read the installed library source, then ran PandasAI against the real five tables with read-only queries. Throwaway code is in `spike/` (git-ignored). No write statement was sent to the database.

## Answers to the eight design questions

| # | Question | Answer |
|---|---|---|
| a | Can generated SQL/code be validated before it runs? | **Yes, by subclassing `Agent`.** PandasAI has no config hook, but all generated code calls `execute_sql_query`, which is `Agent._execute_sql_query` looked up at run time; overriding it (verified by wrapping it on an instance) lets us validate or reject SQL before it reaches the DB. Overriding `Agent.execute_code(code)` lets us AST-check the generated Python before `exec`. |
| b | Can results be intercepted for PII masking? | **Yes**, in the same `_execute_sql_query` override: it returns a DataFrame we can mask. Note the LLM does not see result rows when writing the answer in v3; it writes code, and the code's `result` is returned as-is. So the PII risk is a `DataFrameResponse` carrying PII columns to the user, not the model reading rows. |
| c | Is the retry count configurable? | **Yes**, `pai.config.set({"max_retries": 2})` (default 3). Execution gets up to 2 repair attempts; code generation gets up to 3 attempts. A repair was observed: the first SQL used a column alias that does not exist (`subscription_plan`), the second fixed it. |
| d | How are the connection and credentials supplied? | Only inside each `schema.yaml` under `source.connection` (host, port, database, user, password); no env-variable substitution. Datasets are read from `<project root>/datasets/<org>/<name>/schema.yaml`, where project root is the nearest folder upward from the working directory with a `pyproject.toml`. Config has a `file_manager` setting that may allow another location (not tested). |
| e | How do we capture the SQL for "how I got this"? | Wrap `_execute_sql_query` and record each query (the last successful one is the answer's SQL; earlier ones are failed attempts). `agent.last_generated_code` also holds the final code. |
| f | Is a sandbox available? | An abstract `Sandbox` exists, with a Docker implementation in a separate package (`pandasai-docker`, not installed). Docker 29.9.3 is on this machine. Not tested; recommended as a follow-up, not MVP. |
| g | Do session options (timeout, read-only) reach the connection? | **Not through config** (the connection takes only five fields and opens a new connection per query), **but `PGOPTIONS` works**: with `PGOPTIONS="-c statement_timeout=10000 -c default_transaction_read_only=on"` set in the process, a new connection reported `statement_timeout = 10s` and `default_transaction_read_only = on`. The row cap is applied in our `_execute_sql_query` override (truncate after the query). |
| h | What does `chat()` return? | `NumberResponse`, `DataFrameResponse`, `StringResponse`, `ChartResponse` or `ErrorResponse`, each with `.value` (or `.error`). **`chat()` can also raise**: the delete request produced an uncaught `InvalidOutputValueMismatch`. The engine must wrap every call. |

## What PandasAI already blocks, and what it does not

Tested offline with `is_sql_query_safe` (a pure function):

- **Blocked:** `DELETE`, `DROP`, multi-statement `SELECT 1; DELETE ...`, `SELECT current_user`.
- **Allowed (we must add checks):** `SELECT email FROM users`, `SELECT * FROM pg_user`, `SELECT pg_sleep(5)`.
- **Table allow-list:** enforced only for SQL written as a string literal in the generated code, and only against the loaded datasets.

## Residual risk

Generated Python runs through plain `exec` with full imports (`os`, `socket`, `subprocess` all import; confirmed with a harmless probe). A prompt-injected question could in principle make the model write code that reads the process environment (which holds the OpenAI, Slack and DB secrets) and sends it out. The database itself is safe: the `students` role has `SELECT` only, no `CREATE`, and a 10 s timeout will be forced.

Mitigations for the MVP, all inside our subclass: an AST check before `exec` that rejects imports, `open`, `eval`/`exec`/`__import__`, dunder attribute access and any call other than `execute_sql_query`, pandas/numpy operations and string formatting; our own SQL check (single SELECT, tables from the loaded datasets only, no `pg_*` or `information_schema`, no PII columns selected directly); output scrub. A Docker sandbox would close the remaining gap and is the first follow-up.

## Behaviours that change the plan

1. **Date anchoring needs the schema text.** Without it, "active users in the last 30 days" ran against `CURRENT_DATE` and confidently returned **0**. With the rule in the `sessions` description ("never use CURRENT_DATE; end at MAX(session_date)") the same question returned 25,569, using the data's own latest date. This confirms that definitions in `schema.yaml` descriptions work.
2. **Rates come back as fractions unless told otherwise** (`0.5003` versus `50.03`). Asking "as a percentage" fixed it; the descriptions must say "report rates as percentages", or the eval's 50.03 check will fail.
3. **Drop `alias:` entries** from the schema files. The original `subscriptions` file has `alias: subscription_plan` for `plan`, which sent the first SQL attempt to a column that does not exist.
4. **PandasAI does not refuse PII requests.** "Give me the phone numbers of all users in India" returned 6,238 user ids with no refusal, so our input guardrail (planned) is what refuses it.
5. **Latency is 5 to 19 seconds per question**, so the "thinking" reply in the thread is needed.
6. **Output handling:** a `DataFrameResponse` can be thousands of rows; the engine must summarise it (row count plus first rows) and cap it, not print it.
7. **Dataset location:** the generated datasets must sit in `<repo>/datasets/` (git-ignored) unless a custom `file_manager` works; the plan assumed `semantic/_generated/`.

## Plan changes this implies

- Task 3: templates have no `alias:` lines; descriptions carry the percentage rule and date anchoring; generated datasets go to `<repo>/datasets/` unless a custom file manager is proven, and `.gitignore` gets `datasets/`.
- Task 7: DataFrame responses are summarised and capped; every exception from the reasoner is caught.
- Task 8: `PandasAIReasoner` subclasses `Agent` overriding `execute_code` (AST check) and `_execute_sql_query` (SQL check, PII masking, row cap, SQL capture); `PGOPTIONS` is set at construction; `max_retries` is 2.

## Addendum from Task 3: what the model actually sees

Rendered the real prompt for the five datasets (no LLM call):

- It contains each table's `description` and a JSON list of columns with `name`, `type`, `description`, `expression` and `alias`, followed by five sample rows. **The sample rows use the alias as the column header** and the calculated column appears as a normal column with values.
- **The `relations:` blocks are not in the prompt.** Join guidance therefore lives in the column descriptions ("Foreign key to subscriptions.subscription_id ... one-to-many"), which are in the prompt. The `relations:` blocks stay in the files as documentation.
- **Aliases are labels only:** for Postgres sources the executed SQL uses the real table and column names. Because the sample rows show the aliases, the model writes SQL with them (`subscription_plan`, and `subscription_length_days`, a calculated column that is not a database column). In a live run of "average subscription length in days for annual plans" this failed, the repair prompt returned no code, and `chat()` raised `NoCodeFoundError`. A guard sentence in each column's description ("use the column name plan") did not stop it.
- **Decision (user wants aliases on real and calculated columns):** keep them, and resolve them ourselves in the `_execute_sql_query` override with `sqlglot`: alias to real column; calculated column to its `(expression)`; a bare aliased column in a SELECT list gets `AS <alias>` so the result keeps the name the model's code expects. See plan Task 8.
