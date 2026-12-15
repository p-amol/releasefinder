"""
Draw the two survey pictures used by the README and by both apps.

One script, so the README, the desktop app and the Android app always show
the same pictures. Run from the python/ folder:

    .venv/bin/python ../docs/images/make_survey_images.py

The pictures are sketches, not to scale. Blue marks only what the user types
into the app, green what the app finds, grey dashes what is optional. Lettering is large because a phone
shows the picture only about 6 cm wide.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Polygon, Rectangle

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = [
    ROOT / "python/src/releasefinder/images",
    ROOT / "android/app/src/main/res/drawable-nodpi",
]

ENTER, FIND = "#1a5fb4", "#12805c"  # the user enters, the app finds
TEXT, MUTED = "#191919", "#5a5a5a"
SEA, SEABED, HULL = "#e3f1fb", "#d9c7a3", "#3d4653"
SIZE = 15


def canvas(height):
    """A picture 100 units wide, with equal scales and no axes."""
    fig = plt.figure(figsize=(6, 6 * height / 100), facecolor="white")
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, 100), ylim=(0, height), aspect="equal")
    ax.axis("off")
    return fig, ax


def label(
    ax,
    x,
    y,
    text,
    color=TEXT,
    ha="center",
    va="center",
    size=SIZE,
    bold=False,
    alpha=0.8,
):
    ax.text(
        x,
        y,
        text,
        color=color,
        ha=ha,
        va=va,
        fontsize=size,
        fontweight="bold" if bold else "normal",
        linespacing=1.15,
        zorder=10,
        bbox={"facecolor": "white", "alpha": alpha, "edgecolor": "none", "pad": 1.2},
    )


def arrow(ax, start, end, color, style="<->", width=2.2, dashed=False):
    ax.annotate(
        "",
        xy=end,
        xytext=start,
        arrowprops={
            "arrowstyle": style,
            "color": color,
            "lw": width,
            "shrinkA": 0,
            "shrinkB": 0,
            "mutation_scale": 16,
            "linestyle": "--" if dashed else "-",
        },
        zorder=6,
    )


def ship(ax, x, y, scale=1.0):
    """A ship from the side, floating with its waterline at (x, y)."""

    def at(points):
        return [(x + scale * px, y + scale * py) for px, py in points]

    ax.add_patch(
        Polygon(
            at([(-10, 3), (11, 3), (7.5, -2.5), (-8.5, -2.5)]), color=HULL, zorder=7
        )
    )
    ax.add_patch(
        Polygon(
            at([(-7, 3), (-7, 7), (1, 7), (3, 3)]),
            facecolor="white",
            edgecolor=HULL,
            lw=1.5,
            zorder=7,
        )
    )
    ax.add_patch(
        Polygon(at([(-4.5, 7), (-4.5, 10), (-2, 10), (-2, 7)]), color=HULL, zorder=7)
    )


def key(ax, y):
    """What the two colours mean."""
    for x, color, text in ((5, ENTER, "You enter"), (54, FIND, "The app finds")):
        ax.add_patch(Rectangle((x, y - 1.8), 3.6, 3.6, color=color))
        ax.text(
            x + 5.5, y, text, color=color, fontsize=SIZE, va="center", fontweight="bold"
        )


def deployment():
    """Side view: the anchor-drop position and the release depth to note."""
    fig, ax = canvas(122)
    surface, seabed, drop_x, land_x = 100, 40, 68, 27
    ax.add_patch(Rectangle((0, seabed), 100, surface - seabed, color=SEA))
    ax.add_patch(Rectangle((0, 29), 100, seabed - 29, color=SEABED))
    ax.plot([0, 100], [surface, surface], color="#4a90c2", lw=2)
    label(ax, 2, surface + 3.5, "Sea surface", MUTED, ha="left")
    ship(ax, drop_x, surface)
    label(ax, drop_x, 115, "Anchor-drop position", ENTER, bold=True)

    # The mooring: anchor, release, line and buoy.
    release = (land_x, seabed + 11)
    ax.plot([land_x, land_x], [seabed, 80], color=HULL, lw=2, zorder=4)
    ax.add_patch(Rectangle((land_x - 3, seabed), 6, 3.5, color=HULL, zorder=5))
    ax.add_patch(Circle((land_x, 82), 3.2, color="#e8590c", zorder=5))
    ax.add_patch(
        FancyBboxPatch(
            (land_x - 1.3, release[1] - 2.6),
            2.6,
            5.2,
            boxstyle="round,pad=0.4",
            color=FIND,
            zorder=8,
        )
    )
    label(ax, land_x, 89, "Buoy", MUTED)
    label(ax, land_x - 4, release[1] + 7, "Release", FIND, ha="right", bold=True)

    transducer = (drop_x, surface - 2.5)
    # Optional, so thin and grey: one range from here cannot find the mooring.
    ax.plot(
        [transducer[0], release[0] + 2.2],
        [transducer[1], release[1] + 1.8],
        color=MUTED,
        lw=1.8,
        ls="--",
        zorder=6,
    )
    label(ax, 56, 65, "Slant range\n(optional,\nafter landing)", MUTED, size=SIZE - 2)

    # The one depth to enter: from the transducer down to the release.
    ax.plot([release[0] + 2, drop_x], [release[1]] * 2, color=MUTED, lw=1, ls=":")
    arrow(ax, transducer, (drop_x, release[1]), ENTER, width=3)
    label(ax, drop_x, 83, "Release\ndepth", ENTER, size=SIZE - 1, bold=True, alpha=1)

    # What it is worked out from, not entered, so not blue: the echo sounder,
    # beside the ship, and the two small corrections to it.
    depth_x = 81
    arrow(ax, (depth_x, surface), (depth_x, seabed), TEXT, width=1.8)
    label(
        ax,
        depth_x + 2,
        69,
        "A\nEcho\nsounder",
        TEXT,
        ha="left",
        size=SIZE - 2,
        bold=True,
    )
    arrow(ax, (land_x - 9, seabed), (land_x - 9, release[1]), TEXT, width=1.8)
    label(ax, land_x - 13.5, seabed + 5, "B", TEXT, bold=True)
    ax.plot([drop_x - 12, drop_x], [surface - 2.5] * 2, color=TEXT, lw=1, zorder=6)
    ax.plot([drop_x - 11] * 2, [surface, surface - 2.5], color=TEXT, lw=2.5, zorder=6)
    label(ax, drop_x - 15, surface - 4, "C", TEXT, bold=True)

    # The fall-back: the mooring does not land under the anchor-drop position.
    ax.plot([drop_x] * 2, [release[1], seabed], color=MUTED, lw=1.2, ls=":", zorder=3)
    arrow(ax, (drop_x, seabed + 2), (land_x + 4, seabed + 2), MUTED, style="->")
    label(ax, 50.5, seabed + 6.5, "a few hundred m", size=SIZE - 2)
    ax.text(
        land_x,
        seabed - 5.5,
        "Actual landing position",
        ha="center",
        va="center",
        fontsize=SIZE,
        color=FIND,
        fontweight="bold",
    )

    for text, color, ha in (
        ("Enter release depth ", ENTER, "right"),
        ("= A \N{MINUS SIGN} B \N{MINUS SIGN} C", TEXT, "left"),
    ):
        ax.text(
            61,
            23,
            text,
            ha=ha,
            va="center",
            fontsize=SIZE + 1,
            color=color,
            fontweight="bold",
        )
    ax.text(
        50,
        14.5,
        "A: water depth from the echo sounder\nB: release above seabed   C: transducer below surface",
        ha="center",
        va="center",
        fontsize=SIZE - 3,
        color=TEXT,
    )
    key(ax, 4.5)
    return fig


def recovery():
    """Seen from above at an angle: ranges from all round cross at the release."""
    fig, ax = canvas(128)
    centre_x, surface, seabed, radius, tilt = 50, 99, 47, 38, 0.5

    def on(level, bearing, r):
        a = math.radians(bearing)
        return centre_x + r * math.cos(a), level + tilt * r * math.sin(a)

    ax.add_patch(Ellipse((centre_x, seabed), 96, 96 * tilt, color=SEABED, zorder=1))
    ax.add_patch(
        Ellipse(
            (centre_x, surface), 98, 98 * tilt, color="#cfe6f7", alpha=0.75, zorder=2
        )
    )
    ax.add_patch(
        Ellipse(
            (centre_x, surface),
            2 * radius,
            2 * radius * tilt,
            fill=False,
            edgecolor=ENTER,
            ls="--",
            lw=1.5,
            zorder=3,
        )
    )
    release, above = on(seabed, 200, 12), on(surface, 200, 12)

    # Far ships first, so that the near ones are drawn over them.
    for number, bearing in ((1, 135), (2, 45), (3, -45), (4, -135)):
        x, y = on(surface, bearing, radius)
        ax.plot([x, release[0]], [y - 1.5, release[1]], color=ENTER, lw=2.4, zorder=5)
        ship(ax, x, y, 0.62)
        # Far positions are named above, near ones below and outside their line.
        near = y < surface
        label(
            ax,
            x + (math.copysign(8, x - centre_x) if near else 0),
            y + (-5.5 if near else 9),
            f"Position {number}",
            ENTER,
            bold=True,
            size=SIZE - 1,
        )

    # Anchor drop, and the distance to steam out.
    ax.plot(centre_x, surface, marker="x", ms=13, mew=3.5, color=TEXT, zorder=8)
    arrow(ax, on(surface, 45, 4), on(surface, 45, radius - 8), MUTED)
    label(ax, 52, surface + 11, "1.5 \N{MULTIPLICATION SIGN} depth", size=SIZE - 1)
    label(ax, centre_x + 4, surface - 6, "Anchor drop", size=SIZE - 1)

    ax.plot(
        [release[0], above[0]],
        [release[1], above[1]],
        color=FIND,
        ls=":",
        lw=2.5,
        zorder=6,
    )
    ax.plot(*above, marker="o", ms=12, mfc="white", mec=FIND, mew=3, zorder=8)
    ax.plot(*release, marker="*", ms=27, color=FIND, mec="white", zorder=9)
    label(ax, release[0], release[1] - 7.5, "Release position", FIND, bold=True)
    label(ax, 76, 65, "Slant\nranges", ENTER, bold=True)

    ax.text(
        50,
        14.5,
        "At each position: latitude, longitude, slant range\nAt least 3 positions, 4 or more to check the result",
        ha="center",
        va="center",
        fontsize=SIZE - 2,
        color=ENTER,
    )
    key(ax, 4.5)
    return fig


if __name__ == "__main__":
    for name, draw in (
        ("survey_deployment.png", deployment),
        ("survey_recovery.png", recovery),
    ):
        fig = draw()
        for folder in OUTPUTS:
            folder.mkdir(parents=True, exist_ok=True)
            # No software version in the file, so the bytes depend only on the picture.
            fig.savefig(folder / name, dpi=180, metadata={"Software": None})
            print("wrote", (folder / name).relative_to(ROOT))
        plt.close(fig)
