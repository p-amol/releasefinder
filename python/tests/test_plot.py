"""The survey map must draw offline: at sea there is no internet."""

import io
import socket

import matplotlib
import pytest

matplotlib.use("Agg")

from releasefinder.plot import survey_map
from releasefinder.solver import locate


@pytest.fixture
def no_network(monkeypatch):
    """Make any attempt to open a network connection fail loudly."""

    def refuse(*args, **kwargs):
        raise OSError("network access attempted while offline")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_survey_map_draws_offline(case, no_network):
    stations = case["stations"]
    lats = [s["lat"] for s in stations]
    lons = [s["lon"] for s in stations]
    ranges = [s["slant_range_km"] * 1000 for s in stations]
    options = case.get("options", {})
    fix = locate(
        lats,
        lons,
        ranges,
        depth_m=case["depth_km"] * 1000,
        fit_depth=options.get("fit_depth", False),
        fit_sound_speed=options.get("fit_sound_speed", False),
    )
    anchor = case.get("anchor_drop")
    fig = survey_map(
        lats,
        lons,
        ranges,
        fix,
        anchor=(anchor["lat"], anchor["lon"]) if anchor else None,
    )
    fig.savefig(io.BytesIO(), format="png")  # drawing is when data would load


def test_no_network_fixture_works(no_network):
    with pytest.raises(OSError, match="offline"):
        socket.create_connection(("example.com", 80))
