from importlib import import_module

import pytest


@pytest.mark.parametrize("name", ["gateway", "engine", "guardrails", "semantic", "db"])
def test_subpackages_import(name):
    import_module(f"talk_to_data_slackbot.{name}")


@pytest.mark.parametrize("name", ["subsystem_1", "subsystem_2", "subsystem_3"])
def test_old_placeholders_gone(name):
    with pytest.raises(ModuleNotFoundError):
        import_module(f"talk_to_data_slackbot.{name}")
