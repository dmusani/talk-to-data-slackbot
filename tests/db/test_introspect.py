import pytest

from talk_to_data_slackbot.db.introspect import list_columns
from talk_to_data_slackbot.db.settings import DbSettings

ENV = {"DB_HOST": "h", "DB_PORT": "5432", "DB_NAME": "d", "DB_USER": "u", "DB_PASS": "p"}


class FakeCursor:
    def __init__(self, rows):
        self.rows, self.executed = rows, None

    def execute(self, sql, params=None):
        self.executed = (sql, params)

    def fetchall(self):
        return self.rows


class FakeConn:
    def __init__(self, rows):
        self.cur, self.closed = FakeCursor(rows), False

    def cursor(self):
        return self.cur

    def close(self):
        self.closed = True


def test_list_columns_only_allowed_tables():
    rows = [("users", "user_id", "integer"), ("users", "country", "character varying"),
            ("pg_stat", "x", "integer")]
    conn = FakeConn(rows)
    out = list_columns(DbSettings.from_env(ENV), connect=lambda settings: conn)
    assert out == {"users": [("user_id", "integer"), ("country", "character varying")]}
    assert conn.closed is True
    assert "information_schema.columns" in conn.cur.executed[0]


@pytest.mark.live
def test_live_database_has_the_five_tables():
    import os

    from dotenv import dotenv_values

    env = {**dotenv_values(".env"), **os.environ}
    out = list_columns(DbSettings.from_env(env))
    assert set(out) == {"users", "trials", "subscriptions", "payments", "sessions"}
    assert [c for c, _ in out["users"]] == ["user_id", "signup_date", "country", "device_type"]


@pytest.mark.live
def test_live_allowed_tables_have_no_pii_named_columns():
    import os

    from dotenv import dotenv_values

    from talk_to_data_slackbot.guardrails.pii import check_pii_columns

    env = {**dotenv_values(".env"), **os.environ}
    out = list_columns(DbSettings.from_env(env))
    flagged = {t: check_pii_columns([c for c, _ in cols]) for t, cols in out.items()}
    assert {t: f for t, f in flagged.items() if f} == {}
