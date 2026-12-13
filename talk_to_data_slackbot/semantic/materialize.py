"""Turn the credential-free schema templates into PandasAI datasets.

PandasAI reads the Postgres connection from inside each ``schema.yaml``, so the
committed templates carry none. At startup ``materialize_datasets`` copies them
to a git-ignored folder and fills the connection in from ``DB_*`` variables.
"""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import yaml

TEMPLATES_DIR = Path(__file__).parent / "datasets"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DEST = REPO_ROOT / "datasets"

_ENV_KEYS = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASS")


def allowed_tables() -> frozenset[str]:
    """Names of the tables the bot may query (one folder per table)."""
    return frozenset(p.name for p in (TEMPLATES_DIR / "public").iterdir() if p.is_dir())


def materialize_datasets(env: Mapping[str, str], dest: Path | None = None) -> Path:
    """Write full ``schema.yaml`` copies, with the connection filled in, under ``dest``."""
    for key in _ENV_KEYS:
        if key not in env:
            raise KeyError(f"{key} is required to build the datasets")
    connection = {
        "host": env["DB_HOST"],
        "port": int(env["DB_PORT"]),
        "database": env["DB_NAME"],
        "user": env["DB_USER"],
        "password": env["DB_PASS"],
    }
    dest = Path(dest) if dest is not None else DEFAULT_DEST
    for table in sorted(allowed_tables()):
        schema = yaml.safe_load((TEMPLATES_DIR / "public" / table / "schema.yaml").read_text())
        schema["source"]["connection"] = connection
        out = dest / "public" / table
        out.mkdir(parents=True, exist_ok=True)
        (out / "schema.yaml").write_text(yaml.safe_dump(schema, sort_keys=False, width=100))
    return dest
