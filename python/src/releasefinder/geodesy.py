"""
Conversion between geographic coordinates and a local east/north/up frame in metres.

A survey covers a few kilometres. We pick a reference point (usually the middle
of the ship positions) and express every position as metres east, north and
up from it. An acoustic slant range is then simply the straight-line distance
between two points, sqrt(de**2 + dn**2 + du**2).

How: geographic (lat, lon, height) -> ECEF -> ENU.

- ECEF ("Earth-centred, Earth-fixed") is an ordinary 3D Cartesian system with
  its origin at the Earth's centre. The conversion uses the WGS84 ellipsoid,
  the Earth model GPS positions refer to.
- ENU ("east, north, up") is ECEF shifted to the reference point and rotated
  so the axes point east, north and up there.

Both steps are exact, so distances are correct at any latitude and across the
±180° meridian. (A simpler "metres per degree" scaling is off by several metres
over a 5 km survey at high latitudes, because a degree of longitude has a
different length at the north and south edges of the area.)

Heights are above the WGS84 ellipsoid; within a few km the sea surface is
parallel to it, so a ship is at height 0 and a release at depth d is at -d.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# WGS84 ellipsoid
WGS84_A = 6378137.0  # semi-major axis (equatorial radius), metres
WGS84_F = 1 / 298.257223563  # flattening
WGS84_E2 = WGS84_F * (2 - WGS84_F)  # first eccentricity squared


def geodetic_to_ecef(lat: float, lon: float, h: float = 0.0):
    """Latitude/longitude in degrees and height in metres -> ECEF (x, y, z) in metres."""
    phi, lam = math.radians(lat), math.radians(lon)
    sin_phi = math.sin(phi)
    # Prime-vertical radius of curvature: distance from the surface to the
    # polar axis along the local vertical.
    n = WGS84_A / math.sqrt(1 - WGS84_E2 * sin_phi**2)
    x = (n + h) * math.cos(phi) * math.cos(lam)
    y = (n + h) * math.cos(phi) * math.sin(lam)
    z = (n * (1 - WGS84_E2) + h) * sin_phi
    return x, y, z


def ecef_to_geodetic(x: float, y: float, z: float):
    """ECEF (x, y, z) in metres -> latitude, longitude in degrees and height in metres."""
    lon = math.atan2(y, x)
    p = math.hypot(x, y)  # distance from the polar axis
    # Latitude has no closed form on an ellipsoid; iterate from the spherical
    # guess. Each pass gains several digits; 5 passes reach sub-millimetre.
    phi = math.atan2(z, p * (1 - WGS84_E2))
    h = 0.0
    for _ in range(5):
        sin_phi = math.sin(phi)
        n = WGS84_A / math.sqrt(1 - WGS84_E2 * sin_phi**2)
        if abs(sin_phi) < 0.9:  # pick the form that stays well-conditioned
            h = p / math.cos(phi) - n
        else:  # near the poles cos(phi) -> 0
            h = z / sin_phi - n * (1 - WGS84_E2)
        phi = math.atan2(z, p * (1 - WGS84_E2 * n / (n + h)))
    return math.degrees(phi), math.degrees(lon), h


@dataclass(frozen=True)
class LocalFrame:
    """A local east/north/up frame (metres) with its origin at (lat0, lon0, height 0)."""

    lat0: float
    lon0: float

    def _rotation(self):
        """Rows are the east, north and up unit vectors expressed in ECEF."""
        phi, lam = math.radians(self.lat0), math.radians(self.lon0)
        sp, cp, sl, cl = math.sin(phi), math.cos(phi), math.sin(lam), math.cos(lam)
        return (
            (-sl, cl, 0.0),  # east
            (-sp * cl, -sp * sl, cp),  # north
            (cp * cl, cp * sl, sp),  # up
        )

    def to_local(self, lat: float, lon: float, h: float = 0.0):
        """Latitude/longitude (degrees) and height (m) -> (east, north, up) in metres."""
        x0, y0, z0 = geodetic_to_ecef(self.lat0, self.lon0)
        x, y, z = geodetic_to_ecef(lat, lon, h)
        d = (x - x0, y - y0, z - z0)
        return tuple(sum(r[i] * d[i] for i in range(3)) for r in self._rotation())

    def to_geographic(self, east: float, north: float, up: float = 0.0):
        """(east, north, up) in metres -> latitude, longitude (degrees) and height (m)."""
        x0, y0, z0 = geodetic_to_ecef(self.lat0, self.lon0)
        rot = self._rotation()
        enu = (east, north, up)
        # The rotation is orthonormal, so its inverse is its transpose.
        dx, dy, dz = (sum(rot[r][i] * enu[r] for r in range(3)) for i in range(3))
        return ecef_to_geodetic(x0 + dx, y0 + dy, z0 + dz)

    @classmethod
    def centred_on(cls, lats, lons) -> LocalFrame:
        """A frame centred on the middle of a set of positions (safe across ±180°)."""
        lat0 = sum(lats) / len(lats)
        # Average longitudes relative to the first, so a set straddling ±180°
        # averages to a point among them rather than to the far side of the Earth.
        ref = lons[0]
        offset = sum((lon - ref + 180) % 360 - 180 for lon in lons) / len(lons)
        lon0 = (ref + offset + 180) % 360 - 180
        return cls(lat0, lon0)
