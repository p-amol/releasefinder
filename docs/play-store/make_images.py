"""
Draw the Google Play icon (512 x 512) and banner (1024 x 500).

Run from the python/ folder:

    .venv/bin/python ../docs/play-store/make_images.py

Both repeat the launcher icon: the shapes below are those of
android/app/src/main/res/drawable/ic_launcher_foreground.xml, in its units
(108 x 108, y downwards). Change them together.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Wedge
from PIL import Image

HERE = Path(__file__).resolve().parent
SEA, RELEASE, SEAFLOOR = "#0B3D5C", "#FFC845", "#E0C68A"
DPI = 100


def canvas(width, height, xlim, ylim):
    """A picture of width x height pixels, filled with the icon's blue."""
    fig = plt.figure(figsize=(width / DPI, height / DPI), dpi=DPI, facecolor=SEA)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=xlim, ylim=ylim)
    ax.axis("off")
    return fig, ax


def icon(ax, pixels_per_unit):
    """The release on the seafloor and its sound rings, in the icon's units."""
    ring = 3 * pixels_per_unit * 72 / DPI  # 3 units wide, in points
    for radius in (10, 17, 24):
        # Each ring spans 30 to 150 degrees round the top of the release.
        angles = [math.radians(a) for a in range(30, 151)]
        ax.plot(
            [54 + radius * math.cos(a) for a in angles],
            [54 - radius * math.sin(a) for a in angles],
            color="white",
            lw=ring,
            solid_capstyle="round",
        )
    # Half a unit taller at each end, so that no hairline shows at the joins.
    ax.add_patch(Rectangle((49, 58.5), 10, 16, color=RELEASE, lw=0))
    ax.add_patch(Wedge((54, 59), 5, 180, 360, color=RELEASE, lw=0))
    ax.add_patch(
        FancyBboxPatch(
            (31, 74),
            46,
            3,
            boxstyle="round,pad=0,rounding_size=1.5",
            mutation_aspect=1,
            color=SEAFLOOR,
            lw=0,
        )
    )


def save(fig, name, mode):
    path = HERE / name
    fig.savefig(path, dpi=DPI, facecolor=SEA, metadata={"Software": None})
    plt.close(fig)
    # Google Play wants the icon with an alpha channel, the banner without.
    with Image.open(path) as image:
        image.convert(mode).save(path, optimize=True)
    print("wrote", path.name)


def store_icon():
    """The middle 72 units, which is what a launcher shows. Play rounds it."""
    fig, ax = canvas(512, 512, (18, 90), (90, 18))
    icon(ax, 512 / 72)
    save(fig, "icon.png", "RGBA")


def banner():
    scale = 6.0  # pixels per unit
    left, top = 54 - 235 / scale, 57 - 250 / scale
    fig, ax = canvas(1024, 500, (left, left + 1024 / scale), (top + 500 / scale, top))
    icon(ax, scale)
    x = left + 455 / scale
    apart = ["-liga"]  # draw "fi" and "ffl" as separate letters
    ax.text(
        x,
        50,
        "releasefinder",
        color="white",
        fontsize=44,
        weight="bold",
        fontfeatures=apart,
    )
    ax.text(
        x,
        64,
        "Find your mooring from ship ranges.\nWorks offline, at sea.",
        color="#D7E6F0",
        fontsize=20,
        va="center",
        linespacing=1.4,
        fontfeatures=apart,
    )
    save(fig, "banner.png", "RGB")


if __name__ == "__main__":
    store_icon()
    banner()
