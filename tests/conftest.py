"""pytest configuration: adds the --live flag for tests that use the real internet."""

import pytest


def pytest_addoption(parser):
    parser.addoption("--live", action="store_true", default=False,
                     help="also run tests that use the real internet")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--live"):
        return
    skip_live = pytest.mark.skip(reason="needs the internet: run with --live")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip_live)
