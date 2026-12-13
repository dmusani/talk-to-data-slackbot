"""Database connection settings built from DB_* environment variables."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DbSettings:
    host: str
    port: int
    name: str
    user: str
    password: str = field(repr=False)
    statement_timeout_ms: int = 10_000
    row_limit: int = 100_000  # a query returning more rows is rejected, never truncated

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "DbSettings":
        for key in ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASS"):
            if key not in env:
                raise KeyError(f"{key} is required")
        return cls(env["DB_HOST"], int(env["DB_PORT"]), env["DB_NAME"], env["DB_USER"], env["DB_PASS"])

    def options(self) -> str:
        """libpq options that make every connection read-only with a statement timeout.

        Also usable as the PGOPTIONS environment variable, which is how PandasAI's own
        connections pick them up.
        """
        return f"-c default_transaction_read_only=on -c statement_timeout={self.statement_timeout_ms}"
