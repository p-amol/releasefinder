"""
Plots for the app.

``survey_map`` draws the survey on a plain latitude/longitude grid with
Matplotlib alone, and ``survey_3d`` shows it in 3-D with Plotly. Neither
downloads anything, so both work offline at sea.
"""

import math

import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go
from matplotlib.ticker import MaxNLocator

from releasefinder.geodesy import LocalFrame

# Validated colour-blind-safe categorical colours, and neutral inks.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, MUTED = "#191919", "#666666"


def survey_3d(lats, lons, slant_ranges_m, fix, *, anchor=None):
    """
    Interactive 3-D view of a survey: the ships on the sea surface, the
    release at its depth, and the slant range from each ship down to it.

    Drawn in kilometres east, north and up from the sea surface above the
    fix, in true proportions (the same local frame as ``survey_map`` and the
    solver). Each measured range is also drawn as its circle at the release
    depth: where the sphere of that range cuts the horizontal plane of the
    release. The circles cross at the release.

    Args:
        lats, lons, slant_ranges_m: The survey, as passed to ``locate``.
        fix: The result of ``locate``.
        anchor: Optional (lat, lon) of the anchor drop, shown on the surface.

    Returns:
        A Plotly figure.
    """
    frame = LocalFrame(fix.lat, fix.lon)
    ships = (
        np.array([frame.to_local(a, b) for a, b in zip(lats, lons, strict=True)]) / 1000
    )
    depth = fix.depth_m / 1000
    release = np.array([0.0, 0.0, -depth])
    fig = go.Figure()

    # Sea surface: a pale square framing the ships and the fix.
    points = np.vstack([ships[:, :2], [[0.0, 0.0]]])
    half = max(np.ptp(points[:, 0]), np.ptp(points[:, 1]), 1.0) / 2 * 1.3
    middle = (points.max(axis=0) + points.min(axis=0)) / 2
    xs = [middle[0] - half, middle[0] + half]
    ys = [middle[1] - half, middle[1] + half]
    fig.add_trace(
        go.Surface(
            x=xs,
            y=ys,
            z=[[0.0, 0.0], [0.0, 0.0]],
            colorscale=[[0, BLUE], [1, BLUE]],
            opacity=0.12,
            showscale=False,
            hoverinfo="skip",
            name="sea surface",
        )
    )

    # Range circles at the release depth (true range = measured / factor).
    theta = np.linspace(0, 2 * np.pi, 181)
    for k, (ship, measured) in enumerate(zip(ships, slant_ranges_m, strict=True)):
        true_km = measured / fix.sound_speed_factor / 1000
        if true_km <= depth:
            continue  # shorter than the depth: no circle (noise, overhead)
        radius = math.sqrt(true_km**2 - depth**2)
        fig.add_trace(
            go.Scatter3d(
                x=ship[0] + radius * np.cos(theta),
                y=ship[1] + radius * np.sin(theta),
                z=np.full(theta.size, -depth),
                mode="lines",
                line={"color": BLUE, "width": 2},
                opacity=0.5,
                hoverinfo="skip",
                name="range circles at depth",
                legendgroup="circles",
                showlegend=k == 0,
            )
        )

    # Slant ranges: a line from each ship down to the release.
    for k, (ship, measured, misfit) in enumerate(
        zip(ships, slant_ranges_m, fix.residuals_m, strict=True)
    ):
        fig.add_trace(
            go.Scatter3d(
                x=[ship[0], release[0]],
                y=[ship[1], release[1]],
                z=[ship[2], release[2]],
                mode="lines",
                line={"color": BLUE, "width": 4},
                hovertemplate=(
                    f"Ship {k + 1}: measured {measured / 1000:.3f} km, "
                    f"misfit {misfit:+.1f} m<extra></extra>"
                ),
                name="slant ranges",
                legendgroup="ranges",
                showlegend=k == 0,
            )
        )

    fig.add_trace(
        go.Scatter3d(
            x=ships[:, 0],
            y=ships[:, 1],
            z=ships[:, 2],
            mode="markers+text",
            marker={"size": 5, "color": TEXT},
            text=[f"{k + 1}" for k in range(len(ships))],
            textposition="top center",
            hovertemplate=[
                f"Ship {k + 1}: {lat:.6f}, {lon:.6f}<extra></extra>"
                for k, (lat, lon) in enumerate(zip(lats, lons, strict=True))
            ],
            name="ships",
        )
    )

    # The depth: a dashed line from the surface straight down to the release.
    fig.add_trace(
        go.Scatter3d(
            x=[0.0, 0.0],
            y=[0.0, 0.0],
            z=[0.0, -depth],
            mode="lines",
            line={"color": MUTED, "width": 3, "dash": "dash"},
            hoverinfo="skip",
            name=f"depth {fix.depth_m:.0f} m",
        )
    )
    if fix.alternative is not None:
        alt = frame.to_local(fix.alternative.lat, fix.alternative.lon)
        fig.add_trace(
            go.Scatter3d(
                x=[alt[0] / 1000],
                y=[alt[1] / 1000],
                z=[-fix.alternative.depth_m / 1000],
                mode="markers",
                marker={"size": 6, "color": BLUE, "symbol": "square"},
                hovertemplate="Mirror-image fit<extra></extra>",
                name="mirror-image fit",
            )
        )
    if anchor is not None:
        an = np.array(frame.to_local(*anchor)) / 1000
        fig.add_trace(
            go.Scatter3d(
                x=[an[0]],
                y=[an[1]],
                z=[an[2]],
                mode="markers",
                marker={"size": 6, "color": AQUA, "symbol": "diamond"},
                hovertemplate="Anchor drop<extra></extra>",
                name="anchor drop",
            )
        )
    fig.add_trace(
        go.Scatter3d(
            x=[release[0]],
            y=[release[1]],
            z=[release[2]],
            mode="markers",
            marker={"size": 7, "color": ORANGE, "symbol": "square"},
            hovertemplate=(
                f"Release: {fix.lat:.6f}, {fix.lon:.6f}, "
                f"{fix.depth_m:.0f} m deep<extra></extra>"
            ),
            name="release (fix)",
        )
    )

    fig.update_layout(
        scene={
            "xaxis_title": "East (km)",
            "yaxis_title": "North (km)",
            "zaxis_title": "Up (km)",
            "aspectmode": "data",  # true proportions: 1 km is 1 km every way
            "camera": {"eye": {"x": -1.4, "y": -1.6, "z": 0.8}},
        },
        legend={"x": 0.0, "y": 1.0},
        margin={"l": 0, "r": 0, "b": 0, "t": 10},
        height=650,
    )
    return fig


def _degree_ticks(frame, lo_m, hi_m, along_east):
    """
    Tick positions (metres) at round latitudes or longitudes, and their labels.

    The plot is drawn in metres east/north of the fix, so distances are true
    in both directions; the ticks are placed where round degree values fall.
    """
    if along_east:
        lon_lo = frame.to_geographic(lo_m, 0.0)[1]
        lon_hi = frame.to_geographic(hi_m, 0.0)[1]
        # Unwrap across the +-180 meridian so the range is increasing.
        span = (lon_hi - lon_lo) % 360
        values = MaxNLocator(5).tick_values(lon_lo, lon_lo + span)
        positions = [frame.to_local(frame.lat0, v)[0] for v in values]
        labels = []
        for v in values:
            v = (v + 180) % 360 - 180
            if abs(abs(v) - 180) < 1e-9:
                labels.append("180°")
            else:
                labels.append(f"{abs(v):.4f}°{'E' if v >= 0 else 'W'}")
    else:
        lat_lo = frame.to_geographic(0.0, lo_m)[0]
        lat_hi = frame.to_geographic(0.0, hi_m)[0]
        values = MaxNLocator(5).tick_values(lat_lo, lat_hi)
        positions = [frame.to_local(v, frame.lon0)[1] for v in values]
        labels = [f"{abs(v):.4f}°{'N' if v >= 0 else 'S'}" for v in values]
    keep = [(p, s) for p, s in zip(positions, labels, strict=True) if lo_m <= p <= hi_m]
    return [p for p, _ in keep], [s for _, s in keep]


def _ellipse_points(ellipse, n=120):
    """Outline of an error ellipse, as (east, north) offsets in metres."""
    a, b = ellipse.semi_major_m, ellipse.semi_minor_m
    az = math.radians(ellipse.azimuth_deg)
    # Long axis along the azimuth (clockwise from north).
    major = np.array([math.sin(az), math.cos(az)])
    minor = np.array([math.cos(az), -math.sin(az)])
    t = np.linspace(0, 2 * np.pi, n)
    return np.outer(a * np.cos(t), major) + np.outer(b * np.sin(t), minor)


def survey_map(lats, lons, slant_ranges_m, fix, *, anchor=None, range_sigma_m=5.0):
    """
    Map of a survey and its fix, drawn offline with Matplotlib alone.

    Shows the ships, the horizontal range circle of each measurement, the fix,
    its 95% error ellipse (enlarged in an inset: it is far smaller than the
    survey), the mirror-image alternative if there is one, and the anchor drop.

    Everything is computed in metres east and north of the fix, so circles are
    round on the ground at any latitude and across the +-180 meridian; the
    axes are labelled in degrees.

    Args:
        lats, lons, slant_ranges_m: The survey, as passed to ``locate``.
        fix: The result of ``locate``.
        anchor: Optional (lat, lon) of the anchor drop.
        range_sigma_m: Typical range error, for the error ellipse.

    Returns:
        A Matplotlib figure.
    """
    frame = LocalFrame(fix.lat, fix.lon)
    ships = np.array(
        [frame.to_local(a, b)[:2] for a, b in zip(lats, lons, strict=True)]
    )
    # Horizontal radius of each range: the true distance (range / sound-speed
    # factor) seen from above, at the fix's depth. None if the range is
    # shorter than the depth (possible with noise when nearly overhead).
    true_ranges = np.asarray(slant_ranges_m, dtype=float) / fix.sound_speed_factor
    radii = [
        math.sqrt(r**2 - fix.depth_m**2) if r > fix.depth_m else None
        for r in true_ranges
    ]

    fig, ax = plt.subplots(figsize=(9.5, 6.5))
    theta = np.linspace(0, 2 * np.pi, 361)
    for k, ((e, n), radius) in enumerate(zip(ships, radii, strict=True)):
        if radius is not None:
            ax.plot(
                e + radius * np.cos(theta),
                n + radius * np.sin(theta),
                color=BLUE,
                lw=1,
                alpha=0.6,
                label="range circles" if k == 0 else None,
            )
        ax.plot(e, n, "v", color=TEXT, ms=9, label="ships" if k == 0 else None)
        ax.annotate(f"{k + 1}", (e, n), xytext=(6, 6), textcoords="offset points")

    if fix.alternative is not None:
        alt = frame.to_local(fix.alternative.lat, fix.alternative.lon)
        ax.plot(alt[0], alt[1], "s", color=BLUE, ms=9, label="mirror-image fit")
    if anchor is not None:
        an = frame.to_local(*anchor)
        ax.plot(an[0], an[1], "^", color=AQUA, ms=10, label="anchor drop")
        ax.plot([0, an[0]], [0, an[1]], color=MUTED, lw=1, ls="--")
        ax.annotate(
            f"{math.hypot(an[0], an[1]):.0f} m",
            (an[0] / 2, an[1] / 2),
            xytext=(6, -12),
            textcoords="offset points",
            color=MUTED,
        )
    ax.plot(0, 0, "s", color=ORANGE, ms=10, label="fix")

    # Equal metres in both directions; frame the ships and the fix.
    ax.set_aspect("equal")
    points = np.vstack([ships, [[0.0, 0.0]]])
    half = max(np.ptp(points[:, 0]), np.ptp(points[:, 1]), 1000.0) / 2 * 1.35
    middle = (points.max(axis=0) + points.min(axis=0)) / 2
    ax.set_xlim(middle[0] - half, middle[0] + half)
    ax.set_ylim(middle[1] - half, middle[1] + half)
    for axis, along_east in ((ax.xaxis, True), (ax.yaxis, False)):
        lo, hi = ax.get_xlim() if along_east else ax.get_ylim()
        positions, labels = _degree_ticks(frame, lo, hi, along_east)
        axis.set_ticks(positions, labels)
    ax.tick_params(axis="x", labelrotation=30)
    ax.grid(color="#e4e4e4", lw=0.8)
    # Legend and inset sit to the right of the map, so they never hide a ship.
    ax.legend(loc="upper left", bbox_to_anchor=(1.04, 0.42), fontsize=8)
    ax.set_title(
        f"Fix {abs(fix.lat):.6f}°{'N' if fix.lat >= 0 else 'S'}, "
        f"{abs(fix.lon):.6f}°{'E' if fix.lon >= 0 else 'W'}",
        color=TEXT,
    )

    # Inset: the error ellipse, which is far smaller than the survey.
    ellipse = fix.error_ellipse(range_sigma_m)
    inset = ax.inset_axes([1.12, 0.58, 0.36, 0.36])
    if math.isfinite(ellipse.semi_major_m):
        outline = _ellipse_points(ellipse)
        inset.plot(outline[:, 0], outline[:, 1], color=ORANGE, lw=1.5)
        size = ellipse.semi_major_m * 1.4
        inset.set_title(
            f"95% ellipse ({range_sigma_m:g} m ranges)\n"
            f"{2 * ellipse.semi_major_m:.0f} m by {2 * ellipse.semi_minor_m:.0f} m",
            fontsize=7,
        )
    else:
        size = 10.0
        inset.set_title("position not determined", fontsize=7)
    inset.plot(0, 0, "s", color=ORANGE, ms=5)
    inset.set_xlim(-size, size)
    inset.set_ylim(-size, size)
    inset.set_aspect("equal")
    inset.tick_params(labelsize=6)
    inset.set_xlabel("m east", fontsize=6, labelpad=1)
    inset.set_ylabel("m north", fontsize=6, labelpad=1)
    inset.grid(color="#eeeeee", lw=0.6)
    return fig
