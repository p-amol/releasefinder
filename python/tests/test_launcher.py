"""The `releasefinder` command: what it tells Streamlit before starting."""

import sys

import pytest
from streamlit import config
from streamlit.web import bootstrap

from releasefinder.__main__ import main


@pytest.fixture
def started(monkeypatch):
    """
    Run the launcher through Streamlit's real option parsing, but stop where
    the server would start, and report the options it would have run with.
    """
    seen = {}

    def run(*args, **kwargs):
        seen["usage_stats"] = config.get_option("browser.gatherUsageStats")
        seen["port"] = config.get_option("server.port")

    monkeypatch.setattr(bootstrap, "run", run)

    def start(*args):
        monkeypatch.setattr(sys, "argv", ["releasefinder", *args])
        with pytest.raises(SystemExit) as exit_:
            main()
        assert exit_.value.code in (0, None)
        return seen

    yield start
    config._config_options = None  # forget the options set by this run


def test_usage_statistics_are_off(started):
    assert started()["usage_stats"] is False


def test_command_line_options_still_apply(started):
    assert started("--server.port=8799")["port"] == 8799
