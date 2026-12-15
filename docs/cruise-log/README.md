# Cruise log sheet

What to write down when recovering a mooring, so that the app's fix can be
checked afterwards and tracking of a rising, drifting mooring can be built
and tested on real data (see "Tracking a rising mooring" in the
[roadmap](../roadmap.md)). One well-recorded recovery is already useful.

**If there is time for only one thing: write the time with every range, and
keep ranging after the release** for as long as it is safe and practical.

Fill in one set per mooring, by hand below or in the two CSV files:

| File | For | Opens in the apps? |
|---|---|---|
| [ranges_before_release.csv](ranges_before_release.csv) | Ranges to the mooring on the seabed | Yes: gives the normal fix |
| [recovery_log.csv](recovery_log.csv) | Everything from the release command to the pick-up | No, on purpose: the mooring is moving, and these ranges would spoil the fix |

## How to write it

- **Time:** GPS time (UTC), to the second: `2026-12-15 06:10:05`.
- **Position:** the ship's position at the moment of the ping, not a minute
  later. Decimal degrees (`-0.008671`) with 5 decimals or more, or degrees
  and minutes (`-0 00.5203`) with 3 decimals or more. In the CSV files, south
  and west are **minus**; on paper N/S and E/W are fine.
- **Range:** the slant range in **kilometres**, as the deck unit shows it.
- **Failed pings** after the release: log them too, with the range left empty
  and "no reply" in the notes.

## 1. The mooring (once)

| | |
|---|---|
| Mooring name, date | |
| Anchor-drop position | |
| Echo-sounder depth (m), and where it was taken | |
| Depth is below: sea surface / transducer | |
| Transducer depth below the surface (m) | |
| Height of the release above the seabed (m) | |
| Length of the mooring line (m) | |
| Depth of the top buoy (m) | |
| Deck unit: sound speed setting (m/s) | |
| Echo sounder: sound speed setting (m/s) | |
| Position logged is: GPS antenna / transducer | |
| Antenna to transducer: forward (m), to starboard (m) | |

## 2. Before the release

At least 4 ranges from all round, ideally 1.5 × the water depth away.

| Time (UTC) | Latitude | Longitude | Slant range (km) | Notes |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |

The app's fix: ____________________  depth: ________  misfit: ________

## 3. From the release to the pick-up

**Event** is one of: `release` (command sent), `range`, `sighted`, `pick-up`.
When the buoy is sighted, add its true bearing from the ship and the
estimated distance. At the pick-up, the ship's position is the buoy's.

| Time (UTC) | Event | Latitude | Longitude | Slant range (km) | Buoy bearing (° true) | Buoy distance (m) | Notes |
|---|---|---|---|---|---|---|---|
| | release | | | | | | |
| | range | | | | | | |
| | range | | | | | | |
| | range | | | | | | |
| | range | | | | | | |
| | range | | | | | | |
| | range | | | | | | |
| | sighted | | | | | | |
| | range | | | | | | |
| | pick-up | | | | | | |

## 4. Conditions, if available

| | |
|---|---|
| Surface current: speed, direction it flows **towards** | |
| Deeper current (ship's ADCP): depth, speed, direction towards | |
| Wind: speed, direction it blows **from** | |
| Visibility and sea state | |
