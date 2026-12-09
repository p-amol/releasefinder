"""
Plots for the app.

``survey_map`` draws the survey on a plain latitude/longitude grid with
Matplotlib alone: no map data is downloaded, so it works offline at sea.
"""

import math
import warnings

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go
from matplotlib.ticker import MaxNLocator

from releasefinder.geodesy import LocalFrame

# Validated colour-blind-safe categorical colours, and neutral inks.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, MUTED = "#191919", "#666666"


def plot_cartopy_map(
    locations, distances, estimated_position, anchor=None, show_bathymetry=False
):
    """
    Create a map visualization using cartopy.

    Args:
        locations: List of known location coordinates [(lat1, lon1), (lat2, lon2), ...]
        distances: List of measured distances from each location in km
        estimated_position: Calculated position [latitude, longitude]
        show_bathymetry: Boolean to enable ocean bathymetry

    Returns:
        Matplotlib figure
    """
    # Extract coordinates for easier plotting
    lats = [loc[0] for loc in locations]
    lons = [loc[1] for loc in locations]

    # Convert distances from km to degrees (approximate)
    # 1 degree is roughly 110km at the equator
    dist_degrees = [d / 110 for d in distances]

    # Calculate map boundaries with padding
    est_lat, est_lon = estimated_position
    max_dist_degree = max(dist_degrees)
    padding = 0.05  # Increased padding for better view

    min_lon = min(min(lons), est_lon - max_dist_degree) - padding
    max_lon = max(max(lons), est_lon + max_dist_degree) + padding
    min_lat = min(min(lats), est_lat - max_dist_degree) - padding
    max_lat = max(max(lats), est_lat + max_dist_degree) + padding

    # Create figure
    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())

    # Add grid and set map extent
    ax.gridlines(
        crs=ccrs.PlateCarree(),
        draw_labels=True,
        linewidth=1,
        color="gray",
        alpha=0.5,
        linestyle="--",
    )
    ax.set_extent([min_lon, max_lon, min_lat, max_lat])

    # Add map features
    ax.add_feature(cfeature.OCEAN, zorder=0)

    if show_bathymetry:
        # Add bathymetry if available
        try:
            # Using Natural Earth bathymetry
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_K_200", "10m"),
                facecolor="lightblue",
                zorder=0,
            )
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_J_1000", "10m"),
                facecolor="skyblue",
                zorder=0,
            )
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_I_2000", "10m"),
                facecolor="steelblue",
                zorder=0,
            )
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_H_3000", "10m"),
                facecolor="royalblue",
                zorder=0,
            )
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_G_4000", "10m"),
                facecolor="navy",
                zorder=0,
            )
        except Exception:
            warnings.warn(
                "Bathymetry data could not be loaded. Showing basic ocean map instead.",
                stacklevel=2,
            )
            ax.stock_img()
    else:
        ax.stock_img()

    # Plot circles representing distances
    for i in range(len(locations)):
        ax.add_patch(
            mpatches.Circle(
                xy=[lons[i], lats[i]],
                radius=dist_degrees[i],
                color="red",
                alpha=0.3,
                transform=ccrs.PlateCarree(),
                zorder=30,
            )
        )

    # Plot locations and estimated position
    ax.scatter(lons, lats, s=50, c="darkred", label="Known Locations", zorder=40)
    ax.scatter(
        est_lon,
        est_lat,
        s=100,
        marker="X",
        c="black",
        label="Estimated Sensor Position",
        zorder=50,
    )
    if anchor is not None:
        ax.scatter(
            anchor[1],
            anchor[0],
            s=50,
            marker="^",
            c="yellow",
            label="Anchor drop position",
        )

    ax.legend(loc="upper right")
    plt.title("Sensor Location Triangulation Results")

    return fig


def create_plotly_3d_map(locations, distances, estimated_position):
    """
    Create a 3D visualization of the triangulation using Plotly.

    Args:
        locations: List of known location coordinates [(lat1, lon1), (lat2, lon2), ...]
        distances: List of measured distances from each location in km
        estimated_position: Calculated position [latitude, longitude]

    Returns:
        Plotly figure object
    """
    # Extract coordinates
    lats = [loc[0] for loc in locations]
    lons = [loc[1] for loc in locations]

    # Create the figure
    fig = go.Figure()

    # Add scatter points for known locations
    fig.add_trace(
        go.Scatter3d(
            x=lons,
            y=lats,
            z=[0] * len(locations),  # Place on surface
            mode="markers",
            marker={
                "size": 5,
                "color": "red",
            },
            name="Known Locations",
            text=[
                f"Location {i + 1}: ({lat:.6f}, {lon:.6f})"
                for i, (lat, lon) in enumerate(locations)
            ],
        )
    )

    # Add estimated position
    fig.add_trace(
        go.Scatter3d(
            x=[estimated_position[1]],
            y=[estimated_position[0]],
            z=[0],  # Place on surface
            mode="markers",
            marker={"size": 8, "color": "black", "symbol": "x"},
            name="Estimated Sensor Position",
        )
    )

    # Add distance spheres (simplified as circles on surface)
    for i, (lat, lon) in enumerate(locations):
        # Create circle points
        theta = np.linspace(0, 2 * np.pi, 100)

        # Convert distance to approx degrees (rough approximation)
        radius_deg = distances[i] / 110

        circle_lons = lon + radius_deg * np.cos(theta)
        circle_lats = lat + radius_deg * np.sin(theta)

        fig.add_trace(
            go.Scatter3d(
                x=circle_lons,
                y=circle_lats,
                z=[0] * len(circle_lons),
                mode="lines",
                line={"color": "red", "width": 2},
                opacity=0.5,
                name=f"Distance {i + 1}: {distances[i]:.3f} km",
                showlegend=False,
            )
        )

    # Add lines from each location to estimated position
    for i, (lat, lon) in enumerate(locations):
        fig.add_trace(
            go.Scatter3d(
                x=[lon, estimated_position[1]],
                y=[lat, estimated_position[0]],
                z=[0, 0],
                mode="lines",
                line={"color": "purple", "width": 3},
                opacity=0.7,
                name=f"Path {i + 1}",
                showlegend=False,
            )
        )

    # Set up the layout
    fig.update_layout(
        title="3D Sensor Triangulation Visualization",
        scene={
            "xaxis_title": "Longitude",
            "yaxis_title": "Latitude",
            "zaxis_title": "Elevation",
            "aspectmode": "data",
        },
        margin={"l": 0, "r": 0, "b": 0, "t": 40},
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
