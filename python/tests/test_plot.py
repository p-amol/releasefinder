"""The map and the 3-D view: drawn offline, and true to the solver."""

import io
import math
import socket

import matplotlib
import pytest

matplotlib.use("Agg")

from releasefinder.plot import survey_3d, survey_map
from releasefinder.solver import locate


def solve(case):
    """The survey in a shared case, and the solver's fix for it."""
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
    anchor = (anchor["lat"], anchor["lon"]) if anchor else None
    return lats, lons, ranges, fix, anchor


def test_survey_map_draws_offline(case, no_network):
    lats, lons, ranges, fix, anchor = solve(case)
    fig = survey_map(lats, lons, ranges, fix, anchor=anchor)
    fig.savefig(io.BytesIO(), format="png")  # drawing is when data would load


def traces(fig, name):
    """The traces of a Plotly figure with the given legend name."""
    return [t for t in fig.data if t.name == name]


def test_3d_view_puts_the_release_at_its_depth(case, no_network):
    lats, lons, ranges, fix, anchor = solve(case)
    fig = survey_3d(lats, lons, ranges, fix, anchor=anchor)
    fig.to_json()  # what the app sends to the browser

    [release] = traces(fig, "release (fix)")
    assert (release.x[0], release.y[0]) == (0.0, 0.0)
    assert release.z[0] == pytest.approx(-fix.depth_m / 1000)
    assert bool(traces(fig, "anchor drop")) == (anchor is not None)
    assert bool(traces(fig, "mirror-image fit")) == (fix.alternative is not None)


def test_3d_slant_lines_have_the_predicted_lengths(case):
    lats, lons, ranges, fix, _ = solve(case)
    lines = traces(survey_3d(lats, lons, ranges, fix), "slant ranges")

    assert len(lines) == len(ranges)
    for line, measured, misfit in zip(lines, ranges, fix.residuals_m, strict=True):
        length_m = 1000 * math.dist(
            (line.x[0], line.y[0], line.z[0]), (line.x[1], line.y[1], line.z[1])
        )
        # The solver predicts factor times distance = measured - misfit.
        predicted_m = (measured - misfit) / fix.sound_speed_factor
        assert length_m == pytest.approx(predicted_m, abs=0.01)


def test_3d_range_circles_lie_at_the_release_depth(case):
    lats, lons, ranges, fix, _ = solve(case)
    fig = survey_3d(lats, lons, ranges, fix)
    circles = traces(fig, "range circles at depth")
    ships = traces(fig, "ships")[0]
    depth_km = fix.depth_m / 1000

    assert circles  # every shared case has ranges longer than the depth
    for circle in circles:
        assert set(circle.z) == {-depth_km}
        # Centred under one of the ships, with radius sqrt(range² - depth²).
        centre = (
            (max(circle.x) + min(circle.x)) / 2,
            (max(circle.y) + min(circle.y)) / 2,
        )
        k = min(
            range(len(ranges)),
            key=lambda i: math.dist(centre, (ships.x[i], ships.y[i])),
        )
        true_km = ranges[k] / fix.sound_speed_factor / 1000
        radius = (max(circle.x) - min(circle.x)) / 2
        assert radius == pytest.approx(math.sqrt(true_km**2 - depth_km**2))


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
