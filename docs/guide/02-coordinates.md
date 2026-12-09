# 2. Coordinates: from latitude/longitude to metres

**File:** `python/src/releasefinder/geodesy.py` (about 110 lines)

## The problem with degrees

GPS gives positions as latitude and longitude: angles, in degrees. A slant
range is a distance, in metres. To compare them we need positions in metres.

The tempting shortcut is "one degree is about 111 km". That is true for
latitude, but a degree of **longitude** shrinks as you go towards the poles:

| Latitude | One degree of longitude |
|---|---|
| 0° | 111.3 km |
| 45° | 78.8 km |
| 60° | 55.8 km |
| 80° | 19.4 km |

Longitude also jumps from +180° to −180° at the antimeridian (in the
Pacific). A survey there has ships at 179.99° and −179.99°: numerically 360°
apart, but really 2 km apart.

`geodesy.py` avoids both problems by never doing arithmetic on degrees. It
converts every position into ordinary 3-D coordinates in metres, in two steps:

```
latitude, longitude, height  →  ECEF (x, y, z)  →  local ENU (east, north, up)
```

## Step 1: the Earth's shape, and ECEF

The Earth is close to a sphere but slightly flattened: about 21 km shorter
pole to pole than across the equator. GPS positions refer to a standard
flattened sphere (an *ellipsoid*) called **WGS84**, defined by two numbers:

```python
WGS84_A = 6378137.0              # equatorial radius, metres
WGS84_F = 1 / 298.257223563      # flattening: how much shorter the polar radius is
WGS84_E2 = WGS84_F * (2 - WGS84_F)   # "eccentricity squared", derived from F
```

**ECEF** ("Earth-centred, Earth-fixed") is a plain x, y, z coordinate system
with its origin at the Earth's centre: x points to 0° latitude, 0° longitude;
y to 0°, 90°E; z to the North Pole. In ECEF, the distance between two points
is just Pythagoras in 3-D.

`geodetic_to_ecef(lat, lon, h)` does the conversion:

```python
n = WGS84_A / math.sqrt(1 - WGS84_E2 * sin_phi**2)
x = (n + h) * math.cos(phi) * math.cos(lam)
y = (n + h) * math.cos(phi) * math.sin(lam)
z = (n * (1 - WGS84_E2) + h) * sin_phi
```

Read it like this. On a perfect sphere of radius R, a point at latitude φ
and longitude λ is at `x = R cos φ cos λ`, `y = R cos φ sin λ`, `z = R sin φ`
(the usual spherical coordinates). On the ellipsoid, R is replaced by `n`,
the **prime-vertical radius of curvature**: the distance from the surface,
along the local vertical, to the Earth's axis. It is slightly larger near the
poles, where the ellipsoid is flatter. The `(1 - WGS84_E2)` in `z` accounts
for the squashing. `h` is the height above the ellipsoid: 0 for a ship, −4744
for a release 4744 m below it.

`ecef_to_geodetic(x, y, z)` goes back. Longitude is easy (`atan2(y, x)`).
Latitude has no exact formula on an ellipsoid, so the code starts from a
good guess and improves it five times. Each pass gains several digits, and
five passes reach well below a millimetre.

## Step 2: a local frame, ENU

ECEF numbers are huge (millions of metres) and their axes point in awkward
directions. For a survey a few kilometres across, it is much easier to stand
at one point and use **east, north, up**:

- the origin is a chosen point (`lat0`, `lon0`) on the sea surface;
- the *east* axis points east there, *north* north, *up* straight up.

This is the `LocalFrame` class. Converting a position is: find its ECEF
coordinates, subtract the origin's ECEF coordinates (giving the arrow from the
origin to the point), then ask how far that arrow goes in each of the
east, north and up directions:

```python
def to_local(self, lat: float, lon: float, h: float = 0.0):
    x0, y0, z0 = geodetic_to_ecef(self.lat0, self.lon0)
    x, y, z = geodetic_to_ecef(lat, lon, h)
    d = (x - x0, y - y0, z - z0)            # arrow from origin to point, in ECEF
    return tuple(sum(r[i] * d[i] for i in range(3)) for r in self._rotation())
```

`_rotation()` returns the three unit vectors (east, north, up) written in ECEF
coordinates. "How far the arrow goes in direction u" is the dot product
`u · d`, which is what the last line computes, once for each axis.

`to_geographic` reverses it. The three unit vectors are at right angles and
of length one (they are *orthonormal*), and for such a set, undoing the
rotation just means using the same vectors the other way round (the inverse
of the rotation matrix is its transpose). Then it adds the origin back and
converts ECEF to latitude/longitude.

Both steps are exact, so distances in the local frame are correct at any
latitude and across ±180°. The tests check this to 2 mm over 10 km against an
independent geodesic library.

## Choosing the origin: `centred_on`

The solver puts the origin in the middle of the ship positions. Averaging
latitudes is fine. Averaging longitudes is not, near ±180°: the average of
179.9° and −179.9° is 0°, on the other side of the Earth. So `centred_on`
averages the *differences* from the first longitude, each wrapped into
−180…180:

```python
ref = lons[0]
offset = sum((lon - ref + 180) % 360 - 180 for lon in lons) / len(lons)
lon0 = (ref + offset + 180) % 360 - 180
```

`(x + 180) % 360 - 180` is a common trick: it wraps any angle into the range
−180…180. For 179.9° and −179.9°: the differences from 179.9 are 0 and
+0.2 (not −359.8), the average offset is +0.1, and the centre is 180.0°.

## One more subtlety: the flat frame and the curved sea

The ENU frame is a flat plane touching the Earth at its origin. The sea
surface curves away below that plane: at distance d from the origin it is
lower by about d²/(2R), where R is the Earth's radius: 0.3 m at 2 km, 2 m at
5 km. A ship's `up` coordinate is therefore slightly negative away from the
origin (you will see −0.23 m and −0.40 m in the example). The solver accounts
for this when it places the release (`_release_position` in `solver.py`,
chapter 5).

## Try it yourself

```python
from releasefinder.geodesy import LocalFrame

frame = LocalFrame(60.0, 179.99)            # 60°N, near the antimeridian
east, north, up = frame.to_local(60.0, -179.99)
print(f"{east:.1f} m east, {north:.2f} m north, {up:.2f} m up")

naive = 0.02 * 111_320                       # "a degree is 111 km", ignoring latitude
print(f"naive estimate: {naive:.0f} m")
```

The true distance is about 1116 m. The naive estimate is twice that, because
it ignores the shrinking of longitude at 60°N. The `up` value is slightly
negative, which is the curvature effect above.

Next: [3. The prototype](03-the-prototype.md)
