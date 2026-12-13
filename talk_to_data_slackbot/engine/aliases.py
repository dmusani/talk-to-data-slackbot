"""Resolve column aliases in model-written SQL to real columns.

PandasAI shows the model alias headers but runs SQL against real names, so an
alias becomes its real column, and a calculated column becomes its expression.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError


def resolve_aliases(sql: str, columns: Mapping[str, Sequence[Mapping]]) -> str:
    try:
        tree = sqlglot.parse_one(sql, read="postgres")
    except SqlglotError:
        return sql  # the SQL check rejects what cannot be parsed
    defined = {a.alias for a in tree.find_all(exp.Alias)}
    qualifiers: dict[str, str] = {}
    tables: list[str] = []
    for table in tree.find_all(exp.Table):
        qualifiers[table.alias_or_name] = table.name
        qualifiers[table.name] = table.name
        tables.append(table.name)

    def lookup(column: exp.Column):
        name = column.name
        if name in defined:
            return None
        candidates = [qualifiers[column.table]] if column.table in qualifiers else ([] if column.table else tables)
        hits = [
            c
            for t in dict.fromkeys(candidates)
            for c in columns.get(t, [])
            if (c.get("expression") and name in (c.get("alias"), c["name"]))
            or (c.get("alias") == name and c["name"] != name)
        ]
        return hits[0] if len(hits) == 1 else None

    for column in list(tree.find_all(exp.Column)):
        hit = lookup(column)
        if hit is None:
            continue
        if hit.get("expression"):
            replacement = exp.Paren(this=sqlglot.parse_one(hit["expression"], read="postgres"))
        else:
            replacement = exp.column(hit["name"], table=column.table or None)
        in_select_list = isinstance(column.parent, exp.Select) and column.arg_key == "expressions"
        column.replace(exp.alias_(replacement, column.name) if in_select_list else replacement)
    return tree.sql("postgres")
