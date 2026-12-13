"""Resolve column aliases in model-written SQL to real columns.

PandasAI shows the model alias headers but runs SQL against real names, so an
alias becomes its real column, and a calculated column becomes its expression.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.scope import Scope, traverse_scope


def resolve_aliases(sql: str, columns: Mapping[str, Sequence[Mapping]]) -> str:
    try:
        tree = sqlglot.parse_one(sql, read="postgres")
    except SqlglotError:
        return sql  # the SQL check rejects what cannot be parsed
    defined = {a.alias for a in tree.find_all(exp.Alias)}
    try:
        scopes = traverse_scope(tree)
    except SqlglotError:
        return sql
    for scope in scopes:
        _resolve_in_scope(scope, columns, defined)
    return tree.sql("postgres")


def _resolve_in_scope(scope, columns: Mapping[str, Sequence[Mapping]], defined: set[str]) -> None:
    """Resolve aliases against the real tables this scope reads; leave CTE and subquery outputs alone."""
    real = {name: src.name for name, src in scope.sources.items() if isinstance(src, exp.Table)}
    derived_outputs = {
        out for src in scope.sources.values() if isinstance(src, Scope) for out in src.expression.named_selects
    }

    def lookup(column: exp.Column):
        name = column.name
        if name in defined or name in derived_outputs:
            return None
        if column.table:
            candidates = [real[column.table]] if column.table in real else []
        else:
            candidates = list(real.values())
        hits = [
            c
            for t in dict.fromkeys(candidates)
            for c in columns.get(t, [])
            if (c.get("expression") and name in (c.get("alias"), c["name"]))
            or (c.get("alias") == name and c["name"] != name)
        ]
        return hits[0] if len(hits) == 1 else None

    for column in list(scope.columns):
        hit = lookup(column)
        if hit is None:
            continue
        if hit.get("expression"):
            replacement = exp.Paren(this=sqlglot.parse_one(hit["expression"], read="postgres"))
        else:
            replacement = exp.column(hit["name"], table=column.table or None)
        in_select_list = isinstance(column.parent, exp.Select) and column.arg_key == "expressions"
        column.replace(exp.alias_(replacement, column.name) if in_select_list else replacement)
