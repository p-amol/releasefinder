"""The survey map must draw offline: at sea there is no internet."""

import io
import socket

import matplotlib
import pytest

matplotlib.use("Agg")

from releasefinder.plot import survey_map
from releasefinder.solver import locate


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


def test_no_network_blocks_other_machines(no_network):
    with pytest.raises(OSError, match="offline"):
        socket.create_connection(("example.com", 80))
    with pytest.raises(OSError, match="offline"):
        socket.create_connection(("93.184.216.34", 80))


def test_no_network_allows_local_channels(no_network):
    """Libraries use these internally; they are not the internet."""
    a, b = socket.socketpair()  # what asyncio's event loop creates
    a.close()
    b.close()
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    client = socket.create_connection(server.getsockname())
    client.close()
    server.close()
