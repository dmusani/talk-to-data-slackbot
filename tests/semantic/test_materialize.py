import pytest
import yaml
from pandasai.data_loader.semantic_layer_schema import SemanticLayerSchema

from talk_to_data_slackbot.semantic.materialize import (
    TEMPLATES_DIR,
    allowed_tables,
    materialize_datasets,
)

ENV = {"DB_HOST": "h", "DB_PORT": "5432", "DB_NAME": "d", "DB_USER": "u", "DB_PASS": "p"}


def test_materialize_injects_connection(tmp_path):
    out = materialize_datasets(ENV, dest=tmp_path)
    assert out == tmp_path
    data = yaml.safe_load((tmp_path / "public" / "users" / "schema.yaml").read_text())
    assert data["source"]["connection"] == {
        "host": "h", "port": 5432, "database": "d", "user": "u", "password": "p"}
    template = (TEMPLATES_DIR / "public" / "users" / "schema.yaml").read_text()
    assert "connection" not in template


def test_materialize_writes_all_five(tmp_path):
    materialize_datasets(ENV, dest=tmp_path)
    for t in allowed_tables():
        assert (tmp_path / "public" / t / "schema.yaml").exists()


def test_missing_variable_is_named(tmp_path):
    env = {k: v for k, v in ENV.items() if k != "DB_PASS"}
    with pytest.raises(KeyError, match="DB_PASS"):
        materialize_datasets(env, dest=tmp_path)


def test_materialized_schemas_validate_with_pandasai(tmp_path):
    materialize_datasets(ENV, dest=tmp_path)
    for t in allowed_tables():
        data = yaml.safe_load((tmp_path / "public" / t / "schema.yaml").read_text())
        SemanticLayerSchema(**data)
