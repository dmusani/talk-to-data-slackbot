"""Column metadata (name, alias, expression) read from the schema templates."""
from __future__ import annotations

import yaml

from talk_to_data_slackbot.semantic.materialize import TEMPLATES_DIR, allowed_tables


def load_columns() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for table in sorted(allowed_tables()):
        schema = yaml.safe_load((TEMPLATES_DIR / "public" / table / "schema.yaml").read_text())
        out[table] = [
            {"name": c["name"], "alias": c.get("alias"), "expression": c.get("expression")}
            for c in schema["columns"]
        ]
    return out
