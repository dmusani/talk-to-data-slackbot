import os

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "live: needs the real database or APIs; run with RUN_LIVE=1")


def pytest_collection_modifyitems(config, items):
    if os.environ.get("RUN_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set RUN_LIVE=1 to run")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)
