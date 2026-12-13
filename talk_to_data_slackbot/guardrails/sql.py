"""Validate generated SQL before it reaches the database."""
from __future__ import annotations

from collections.abc import Collection

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.scope import traverse_scope

from talk_to_data_slackbot.guardrails.pii import check_pii_columns
from talk_to_data_slackbot.guardrails.violations import GuardrailViolation

# Functions sqlglot does not model (so they parse as Anonymous) are allowed only if listed here;
# anything else, notably query_to_xml, table_to_xml, dblink and pg_*, can run SQL held in a string.
_ALLOWED_UNMODELLED_FUNCTIONS = {
    "date_trunc", "to_char", "to_date", "date_part", "age", "make_date", "nullif", "greatest", "least",
    "percentile_cont", "percentile_disc", "mode", "stddev", "stddev_pop", "stddev_samp", "variance",
    "var_pop", "var_samp", "floor", "ceil", "ceiling", "trunc", "sign", "sqrt", "power", "ln", "log",
    "exp", "mod", "btrim", "ltrim", "rtrim", "length", "char_length", "left", "right", "split_part",
    "lower", "upper", "concat", "concat_ws", "replace", "substr", "substring", "position", "strpos",
    "initcap", "bool_and", "bool_or", "every", "regexp_replace",
}
_DENIED_FUNCTIONS = {
    "current_setting", "set_config", "lo_import", "lo_export", "dblink", "version",
    "current_user", "session_user", "current_database", "current_schema",
}


def validate_sql(sql: str, allowed_tables: Collection[str]) -> None:
    """Raise GuardrailViolation unless ``sql`` is one SELECT over allow-listed tables."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except SqlglotError as exc:
        raise GuardrailViolation("SQL could not be parsed") from exc
    if len(statements) != 1:
        raise GuardrailViolation("exactly one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union)):
        raise GuardrailViolation("only SELECT statements are allowed")

    allowed = {t.lower() for t in allowed_tables}
    try:
        scopes = traverse_scope(tree)
    except Exception as exc:  # fail closed on anything the optimizer cannot resolve
        raise GuardrailViolation("SQL scope could not be resolved") from exc
    for scope in scopes:
        for source in scope.sources.values():
            # A name defined by a WITH clause resolves to a Scope, not a Table, so a CTE can never
            # stand in for a real table that is not allowed.
            if isinstance(source, exp.Table):
                if source.db and source.db.lower() != "public":
                    raise GuardrailViolation(f"schema {source.db} is not allowed")
                if source.name.lower() not in allowed:
                    raise GuardrailViolation(f"table {source.name} is not allowed")

    for func in tree.find_all(exp.Func):
        if isinstance(func, exp.Anonymous):
            if func.name.lower() not in _ALLOWED_UNMODELLED_FUNCTIONS:
                raise GuardrailViolation(f"function {func.name} is not allowed")
            continue
        name = func.sql_name().lower()
        if name.startswith("pg_") or name in _DENIED_FUNCTIONS:
            raise GuardrailViolation(f"function {name} is not allowed")

    for column in tree.find_all(exp.Column):
        if check_pii_columns([column.name]) and not isinstance(column.find_ancestor(exp.AggFunc), exp.Count):
            # only COUNT / COUNT(DISTINCT) may touch a PII column: MIN, MAX, string_agg etc. return values
            raise GuardrailViolation(f"column {column.name} may hold personal data")
