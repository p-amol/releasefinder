"""
Draw the figures for the learning guide (docs/guide/).

Every figure is computed with the real releasefinder code, so the pictures
show what the code actually does. Run from the python/ folder after changing
the solver:

    .venv/bin/python ../docs/guide/figures/make_figures.py
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Ellipse

from releasefinder import solver
from releasefinder.geodesy import LocalFrame, geodetic_to_ecef

OUT = Path(__file__).resolve().parent
TESTDATA = OUT.parents[2] / "testdata"

# Validated categorical colours (first three slots), text and neutral inks.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, MUTED, FAINT = "#191919", "#666666", "#c8c8c8"

plt.rcParams.update(
    {
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "font.size": 10,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": TEXT,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.grid": True,
        "grid.color": "#ececec",
        "grid.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "lines.linewidth": 2,
        "legend.frameon": False,
    }
)


def save(fig, name):
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def example_survey():
    case = json.loads((TESTDATA / "example_equator.json").read_text())
    st = case["stations"]
    lats = [s["lat"] for s in st]
    lons = [s["lon"] for s in st]
    ranges = np.array([s["slant_range_km"] * 1000 for s in st])
    return case, lats, lons, ranges, case["depth_km"] * 1000


def cost_grid(ships, ranges, depth, east, north):
    """Sum of squared residuals on a grid of trial release positions."""
    cost = np.zeros((len(north), len(east)))
    for i, n in enumerate(north):
        for j, e in enumerate(east):
            rho, _ = solver._predicted_ranges(ships, e, n, depth, 1.0)
            cost[i, j] = np.sum((ranges - rho) ** 2)
    return cost


# --- 1. Side view: slant range, depth and horizontal distance ----------------


def fig_geometry():
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.grid(False)
    ax.axis("off")
    ax.axhline(0, color=BLUE, lw=1.5)
    ax.text(9.6, 0.15, "sea surface", color=BLUE, ha="right")
    ax.fill_between([-1.6, 10], -4.6, -5, color="#e9e2d0")
    ax.text(9.6, -4.9, "seafloor", color=MUTED, ha="right", va="center")
    ship = (1.0, 0.0)
    release = (7.0, -4.3)
    ax.plot(*ship, marker="v", ms=14, color=TEXT)
    ax.text(ship[0] - 0.35, -0.45, "ship +\ntransducer", ha="right", color=TEXT)
    ax.plot(*release, marker="s", ms=10, color=ORANGE)
    ax.text(release[0] + 0.25, release[1] + 0.2, "release", color=TEXT)
    ax.plot([ship[0], release[0]], [ship[1], release[1]], color=TEXT)
    ax.text(2.2, -2.9, "slant range S\n(what is measured)", color=TEXT, ha="center")
    ax.plot([release[0], release[0]], [0, release[1]], color=MUTED, ls="--", lw=1.2)
    ax.text(release[0] + 0.15, -2.2, "depth d", color=MUTED)
    ax.annotate(
        "",
        xy=(release[0], 0.55),
        xytext=(ship[0], 0.55),
        arrowprops={"arrowstyle": "<->", "color": MUTED, "lw": 1.2},
    )
    ax.text(4.0, 0.7, "horizontal distance h", ha="center", color=MUTED)
    ax.text(-0.4, -3.8, "S² = h² + d²", fontsize=12, color=TEXT)
    ax.set_xlim(-1.6, 10)
    ax.set_ylim(-5, 1.4)
    save(fig, "geometry.png")


# --- 2. Top view of the example survey ------------------------------------------


def fig_range_circles():
    case, lats, lons, ranges, depth = example_survey()
    fix = solver.locate(lats, lons, ranges, depth)
    frame = LocalFrame(fix.lat, fix.lon)
    ships = np.array(
        [frame.to_local(a, b)[:2] for a, b in zip(lats, lons, strict=True)]
    )
    horiz = np.sqrt(ranges**2 - depth**2)
    anchor = frame.to_local(case["anchor_drop"]["lat"], case["anchor_drop"]["lon"])

    fig, ax = plt.subplots(figsize=(6, 6))
    theta = np.linspace(0, 2 * np.pi, 361)
    for k, ((e, n), h) in enumerate(zip(ships, horiz, strict=True)):
        ax.plot(e + h * np.cos(theta), n + h * np.sin(theta), color=BLUE, lw=1.2)
        ax.plot(e, n, "v", color=TEXT, ms=9)
        ax.text(e + 80, n + 80, f"ship {k + 1}", color=TEXT)
    ax.plot(0, 0, "s", color=ORANGE, ms=9, label="solver's fix")
    ax.plot(anchor[0], anchor[1], "^", color=AQUA, ms=9, label="anchor drop")
    ax.annotate(
        f"{math.hypot(*anchor[:2]):.0f} m",
        xy=(anchor[0] / 2, anchor[1] / 2),
        xytext=(anchor[0] / 2 + 250, anchor[1] / 2 - 150),
        color=MUTED,
    )
    ax.plot([0, anchor[0]], [0, anchor[1]], color=MUTED, lw=1, ls="--")
    ax.set_aspect("equal")
    ax.set_xlabel("east of the fix (m)")
    ax.set_ylabel("north of the fix (m)")
    ax.set_title(
        "Example survey: each circle is one range\n"
        "(horizontal distance around the ship)",
        color=TEXT,
    )
    ax.legend(loc="lower left")
    save(fig, "range_circles.png")


# --- 3. Why converting slant range to horizontal distance hurts ---------------------


def fig_overhead_error():
    *_, ranges, depth = example_survey()
    ratio = np.linspace(0.05, 4, 400)  # horizontal distance / depth
    magnification = np.sqrt(ratio**2 + 1) / ratio  # dh/dS = S / h
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    ax.plot(ratio, magnification, color=BLUE)
    ax.set_yscale("log")
    ax.set_yticks([1, 2, 3, 5, 10, 20])
    ax.set_yticklabels(["1", "2", "3", "5", "10", "20"])
    ax.minorticks_off()
    ax.set_xlabel("horizontal distance ÷ depth")
    ax.set_ylabel("metres of error in h\nper metre of error in S")
    ax.axhline(1, color=MUTED, lw=1, ls=":")
    horiz = np.sqrt(ranges**2 - depth**2)
    for h in horiz:
        r = h / depth
        ax.plot(r, math.sqrt(r**2 + 1) / r, "o", color=ORANGE, ms=8)
    ax.text(
        horiz[0] / depth + 0.1,
        3.2,
        "example survey\n(three ranges)",
        color=TEXT,
    )
    ax.text(2.4, 1.15, "no magnification", color=MUTED)
    ax.set_title(
        "Converting S to h = √(S² − d²) magnifies errors near overhead",  # noqa: RUF001
        color=TEXT,
    )
    save(fig, "overhead_error.png")


# --- 4. The cost landscape and the solver's path ---------------------------------------


def fig_cost_landscape():
    _, lats, lons, ranges, depth = example_survey()
    frame = LocalFrame.centred_on(lats, lons)
    ships = np.array([frame.to_local(a, b) for a, b in zip(lats, lons, strict=True)])
    east = np.linspace(-2500, 2500, 161)
    north = np.linspace(-2000, 3000, 161)
    cost = cost_grid(ships, ranges, depth, east, north)

    fig, ax = plt.subplots(figsize=(6.5, 6))
    levels = np.logspace(np.log10(cost.min() + 1), np.log10(cost.max()), 14)
    cs = ax.contour(east, north, cost, levels=levels, colors=FAINT, linewidths=0.8)
    ax.clabel(cs, cs.levels[::3], fmt=lambda v: f"{v:.0e} m²", fontsize=7)
    ax.plot(ships[:, 0], ships[:, 1], "v", color=TEXT, ms=9, label="ships")

    # The path of Levenberg-Marquardt from a poor start (the nearest ship, as
    # the prototype did): run 0, 1, 2, ... iterations and record where it is.
    start = ships[int(np.argmin(ranges)), :2] + np.array([0.0, 1.0])
    path = []
    for k in range(12):
        s = solver._refine(
            ships, ranges, np.append(start, [depth, 1.0]), [0, 1], k, 1e-4
        )
        path.append(s.p[:2])
    path = np.array(path)
    ax.plot(
        path[:, 0],
        path[:, 1],
        "-o",
        color=BLUE,
        ms=5,
        lw=1.5,
        label="solver steps from a poor start",
    )
    first, _ = solver._first_estimates(ships, ranges, depth)
    ax.plot(
        *first,
        "D",
        color=AQUA,
        ms=11,
        label="closed-form first estimate\n(lands almost on the minimum)",
    )
    best = path[-1]
    ax.plot(*best, "s", color=ORANGE, ms=9, label="minimum (the fix)")
    ax.set_aspect("equal")
    ax.set_xlabel("east (m)")
    ax.set_ylabel("north (m)")
    ax.set_title(
        "Cost = Σ (measured − predicted range)²\n"  # noqa: RUF001
        "contours of equal cost; the fix is at the bottom of the bowl",
        color=TEXT,
    )
    ax.legend(loc="lower left", fontsize=8)
    save(fig, "cost_landscape.png")


# --- 5. Ships in a line: the mirror-image minimum ---------------------------------------


def track(bend):
    """Three ships on a north-south track 3 km east of a release at 30N 20E."""
    lat, lon, depth = 30.0, 20.0, 4000.0
    frame = LocalFrame(lat, lon)
    release = geodetic_to_ecef(lat, lon, -depth)
    lats, lons, ranges = [], [], []
    for n in (-4000, 0, 4000):
        a, b, _ = frame.to_geographic(3000 + bend * (n / 4000) ** 2, n)
        lats.append(a)
        lons.append(b)
        ranges.append(math.dist(geodetic_to_ecef(a, b), release))
    return frame, lats, lons, np.array(ranges), depth


def fig_mirror():
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), sharey=True)
    for ax, bend in zip(axes, (0, 300), strict=True):
        frame, lats, lons, ranges, depth = track(bend)
        ships = np.array(
            [frame.to_local(a, b) for a, b in zip(lats, lons, strict=True)]
        )
        east = np.linspace(-2500, 8500, 221)
        north = np.linspace(-5000, 5000, 201)
        cost = cost_grid(ships, ranges, depth, east, north)
        levels = np.logspace(0, np.log10(cost.max()), 16)
        ax.contour(east, north, cost + 1, levels=levels, colors=FAINT, linewidths=0.8)
        ax.plot(ships[:, 0], ships[:, 1], "v", color=TEXT, ms=9, label="ships")
        fix = solver.locate(lats, lons, ranges, depth)
        pts = [fix] + ([fix.alternative] if fix.alternative else [])
        for f, colour, label in zip(
            pts, (ORANGE, BLUE), ("best fit", "other side"), strict=False
        ):
            e, n, _ = frame.to_local(f.lat, f.lon)
            ax.plot(
                e, n, "s", color=colour, ms=9, label=f"{label}: RMS {f.rms_m:.1f} m"
            )
        ax.plot(0, 0, "+", color=TEXT, ms=14, mew=2, label="true release")
        ax.plot(
            ships[:, 0], ships[:, 1], color=MUTED, lw=1, ls="--", label="ship track"
        )
        ax.set_aspect("equal")
        ax.set_ylim(-5000, 8000)  # room for the legend above the ships
        ax.set_xlabel("east (m)")
        ax.set_title(
            "straight track: two equal minima"
            if bend == 0
            else "track bent 300 m: the wrong side fits worse",
            color=TEXT,
        )
        ax.legend(loc="upper right", fontsize=8)
    axes[0].set_ylabel("north (m)")
    save(fig, "mirror.png")


# --- 6. Error ellipses checked against simulated noisy surveys ---------------------------


def circle_survey(bearings, noise, seed):
    lat, lon, depth, radius = 30.0, 20.0, 4000.0, 6000.0
    frame = LocalFrame(lat, lon)
    release = geodetic_to_ecef(lat, lon, -depth)
    rng = random.Random(seed)
    lats, lons, ranges = [], [], []
    for b in bearings:
        r = math.radians(b)
        a, c, _ = frame.to_geographic(radius * math.sin(r), radius * math.cos(r))
        lats.append(a)
        lons.append(c)
        ranges.append(math.dist(geodetic_to_ecef(a, c), release) + rng.gauss(0, noise))
    return frame, lats, lons, ranges, depth


def fig_ellipse():
    sigma, trials = 5.0, 300
    layouts = {
        "ships all round (6)": [0, 60, 120, 180, 240, 300],
        "ships all to the east (3)": [60, 90, 120],
    }
    fig, axes = plt.subplots(1, 2, figsize=(10, 5), sharex=True, sharey=True)
    for ax, (title, bearings) in zip(axes, layouts.items(), strict=True):
        frame, lats, lons, ranges, depth = circle_survey(bearings, 0.0, 0)
        exact = solver.locate(lats, lons, ranges, depth)
        ell = exact.error_ellipse(sigma)
        k2 = -2 * math.log(1 - 0.95)
        cinv = np.linalg.inv(exact.covariance[:2, :2] * sigma**2)
        pts, inside = [], 0
        for seed in range(trials):
            _, la, lo, r, _ = circle_survey(bearings, sigma, seed + 1)
            f = solver.locate(la, lo, r, depth)
            d = np.array(frame.to_local(f.lat, f.lon)[:2])
            pts.append(d)
            inside += d @ cinv @ d <= k2
        pts = np.array(pts)
        ax.plot(
            pts[:, 0],
            pts[:, 1],
            "o",
            color=BLUE,
            ms=3,
            alpha=0.5,
            label=f"{trials} simulated fixes",
        )
        ax.add_patch(
            Ellipse(
                (0, 0),
                2 * ell.semi_major_m,
                2 * ell.semi_minor_m,
                angle=90 - ell.azimuth_deg,
                fill=False,
                color=ORANGE,
                lw=2,
                label="95% error ellipse",
            )
        )
        ax.plot(0, 0, "+", color=TEXT, ms=12, mew=2, label="true release")
        ax.set_aspect("equal")
        ax.set_xlabel("east error (m)")
        ax.set_title(
            f"{title}\n{inside / trials:.0%} of fixes inside the ellipse", color=TEXT
        )
    axes[0].set_ylabel("north error (m)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.04))
    fig.text(
        0.5,
        1.02,
        "Simulated surveys with 5 m random range errors (not real data)",
        ha="center",
        color=MUTED,
        fontsize=9,
    )
    save(fig, "ellipse.png")


# --- 7. The app's offline survey map ---------------------------------------------


def fig_app_map():
    from releasefinder.plot import survey_map

    case, lats, lons, ranges, depth = example_survey()
    fix = solver.locate(lats, lons, ranges, depth)
    anchor = (case["anchor_drop"]["lat"], case["anchor_drop"]["lon"])
    fig = survey_map(lats, lons, ranges, fix, anchor=anchor, range_sigma_m=5.0)
    save(fig, "app_map.png")


if __name__ == "__main__":
    fig_geometry()
    fig_range_circles()
    fig_overhead_error()
    fig_cost_landscape()
    fig_mirror()
    fig_ellipse()
    fig_app_map()
