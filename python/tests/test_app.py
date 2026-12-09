"""Run the Streamlit app headlessly on its built-in example data."""

import socket
from pathlib import Path

import pytest

import releasefinder

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

APP = Path(releasefinder.__file__).with_name("app.py")


@pytest.fixture
def no_network(monkeypatch):
    """Make any attempt to open a network connection fail loudly."""

    def refuse(*args, **kwargs):
        raise OSError("network access attempted while offline")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def run_example(view="Map"):
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    at.sidebar.radio[0].set_value(view).run()
    at.sidebar.button[0].click().run()
    return at


@pytest.mark.parametrize("view", ["Map", "3D view"])
def test_example_calculation_runs_offline(view, no_network):
    at = run_example(view)

    assert not at.exception
    assert not at.error
    assert not at.warning  # the example survey has good geometry
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Estimated Latitude"] == "0.003617°N"
    assert metrics["Estimated Longitude"] == "77.362780°E"
    assert metrics["Depth (given)"] == "4744 m"
    assert metrics["RMS misfit"] == "12.6 m"


def test_fitting_depth_needs_four_rows():
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    fit_depth = next(
        c for c in at.sidebar.checkbox if c.label.startswith("Fit the depth")
    )
    fit_depth.check().run()
    assert any("At least 4 complete rows" in w.value for w in at.warning)


def test_depth_from_an_earlier_version_csv():
    import pandas as pd

    from releasefinder.app import depth_from_old_column

    old = pd.DataFrame({"Depth (km)": [4.7, 4.8, None, 0.0]})
    assert depth_from_old_column(old) == pytest.approx(4750.0)
    assert depth_from_old_column(pd.DataFrame({"Latitude": [0.0]})) is None
