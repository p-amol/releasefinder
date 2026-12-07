"""Smoke test: run the Streamlit app headlessly on its built-in example data."""

from pathlib import Path

import pytest

import releasefinder

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

APP = Path(releasefinder.__file__).with_name("app.py")


def test_example_calculation_runs():
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    at.sidebar.button[0].click().run()

    assert not at.exception
    assert not at.error
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Estimated Latitude"] == "0.003664°"
    assert metrics["Estimated Longitude"] == "77.362791°"
