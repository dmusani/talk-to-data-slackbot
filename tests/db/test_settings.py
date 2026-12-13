import pytest

from talk_to_data_slackbot.db.settings import DbSettings

ENV = {"DB_HOST": "h", "DB_PORT": "5432", "DB_NAME": "d", "DB_USER": "u", "DB_PASS": "p4ss"}


def test_from_env():
    s = DbSettings.from_env(ENV)
    assert (s.host, s.port, s.name, s.user, s.password) == ("h", 5432, "d", "u", "p4ss")
    assert (s.statement_timeout_ms, s.row_limit) == (10_000, 100_000)


def test_missing_var_names_it():
    env = {k: v for k, v in ENV.items() if k != "DB_PASS"}
    with pytest.raises(KeyError, match="DB_PASS"):
        DbSettings.from_env(env)


def test_options_string():
    assert DbSettings.from_env(ENV).options() == (
        "-c default_transaction_read_only=on -c statement_timeout=10000"
    )


def test_repr_hides_password():
    assert "p4ss" not in repr(DbSettings.from_env(ENV))
