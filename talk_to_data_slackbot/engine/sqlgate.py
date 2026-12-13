"""Every SQL statement the reasoner runs goes through here: resolve, validate, execute, record."""
from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence

import pandas as pd

from talk_to_data_slackbot.engine.aliases import resolve_aliases
from talk_to_data_slackbot.guardrails.sql import validate_sql
from talk_to_data_slackbot.guardrails.violations import GuardrailViolation


class SqlGate:
    def __init__(self, allowed_tables: Collection[str], columns: Mapping[str, Sequence[Mapping]], row_limit: int):
        self.allowed_tables, self.columns, self.row_limit = frozenset(allowed_tables), columns, row_limit
        self.sqls: list[str] = []
        self.row_counts: list[int] = []

    def run(self, execute: Callable[[str], pd.DataFrame], sql: str) -> pd.DataFrame:
        resolved = resolve_aliases(sql, self.columns)
        validate_sql(resolved, self.allowed_tables)  # raises GuardrailViolation before anything runs
        self.sqls.append(resolved)
        df = execute(resolved)
        self.row_counts.append(len(df))
        if len(df) > self.row_limit:
            # Never truncate: generated code may count rows, and a cut-off frame would give a wrong count.
            raise GuardrailViolation(f"result has more than {self.row_limit} rows; aggregate in SQL instead")
        return df
