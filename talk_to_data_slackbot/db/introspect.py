"""Read column names and types for the allow-listed tables."""
from __future__ import annotations

from collections.abc import Callable

import psycopg2

from talk_to_data_slackbot.db.settings import DbSettings
from talk_to_data_slackbot.semantic.materialize import allowed_tables

_SQL = (
    "SELECT table_name, column_name, data_type FROM information_schema.columns "
    "WHERE table_schema = 'public' AND table_name = ANY(%s) "
    "ORDER BY table_name, ordinal_position"
)


def _connect(settings: DbSettings):
    return psycopg2.connect(
        host=settings.host, port=settings.port, dbname=settings.name,
        user=settings.user, password=settings.password, options=settings.options(),
    )


def list_columns(settings: DbSettings, connect: Callable[[DbSettings], object] = _connect) -> dict[str, list[tuple[str, str]]]:
    allowed = allowed_tables()
    conn = connect(settings)
    try:
        cur = conn.cursor()
        cur.execute(_SQL, (sorted(allowed),))
        rows = cur.fetchall()
    finally:
        conn.close()
    out: dict[str, list[tuple[str, str]]] = {}
    for table, column, data_type in rows:
        if table in allowed:
            out.setdefault(table, []).append((column, data_type))
    return out
