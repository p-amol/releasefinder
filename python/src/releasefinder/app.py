"""
Streamlit app: locate an acoustic release from ship slant ranges.

Streamlit runs this whole script from top to bottom on every interaction;
each widget call draws the widget and returns its current value. See
docs/guide/09-the-app.md.
"""

import math
import re
from pathlib import Path

import pandas as pd
import streamlit as st

from releasefinder.geodesy import LocalFrame
from releasefinder.plot import survey_3d, survey_map
from releasefinder.solver import geometry_warnings, locate, ranges_needed

# Table columns. "Distance (km)" is the measured slant range; the name is kept
# so that CSV files written for the earlier version still load.
COLUMNS = ["Latitude", "Longitude", "Distance (km)"]
OLD_DEPTH_COLUMN = "Depth (km)"  # per-row depth, from the earlier version
EXAMPLE_DEPTH_M = 4744.0


LIMITS = {"Latitude": (-90, 90), "Longitude": (-180, 180)}

# The two ways the table shows positions. In degrees and minutes each
# position takes three columns: whole degrees, minutes, and the hemisphere,
# which alone gives the sign (no minus key needed, and 0 30 S is not "-0").
DECIMAL_FORMAT = "Decimal degrees"
DM_FORMAT = "Degrees and minutes"
DM_PARTS = {  # position: degrees column, minutes column, side column, letters
    "Latitude": ("Lat deg", "Lat min", "N/S", "N", "S"),
    "Longitude": ("Lon deg", "Lon min", "E/W", "E", "W"),
}
DM_COLUMNS = [*DM_PARTS["Latitude"][:3], *DM_PARTS["Longitude"][:3], COLUMNS[2]]
SIDE_COLUMNS = [parts[2] for parts in DM_PARTS.values()]
SHOWN_PROBLEMS = 10  # list at most this many skipped rows by name

# Positions are written in decimal degrees (12.576117) or in degrees and
# minutes separated by a space (12 34.567), as GPS units show them but
# without the degree sign, which a phone's number keypad lacks. A minus sign
# means south or west in both.
DECIMAL = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")
DEGREES_MINUTES = re.compile(r"([+-]?)(\d+)\s+(\d+\.?\d*|\.\d+)")
POSITION_HINT = "write 12.5761 or 12 34.567"


def parse_coordinate(raw):
    """
    A latitude or longitude in decimal degrees, from a number or from text in
    either format.

    Returns:
        (value, None), or (None, reason) when it is not a position: the
        reason completes a sentence that starts with the column name.
    """
    if not isinstance(raw, str):
        value = float(raw)
        if math.isfinite(value):
            return value, None
        return None, f"'{raw}' is not a position ({POSITION_HINT})"
    text = raw.strip()
    match = DEGREES_MINUTES.fullmatch(text)
    if match:
        sign, degrees, minutes = match.groups()
        if float(minutes) >= 60:
            return None, (
                f"'{text}' has {float(minutes):g} minutes; minutes must be below 60"
            )
        # The sign belongs to the whole value: -0 30 is half a degree south,
        # although the degrees, -0, are just 0.
        value = int(degrees) + float(minutes) / 60
        return (-value if sign == "-" else value), None
    if DECIMAL.fullmatch(text):
        return float(text), None
    return None, f"'{text}' is not a position ({POSITION_HINT})"


WHOLE = re.compile(r"\d+")
UNSIGNED = re.compile(r"\d+\.?\d*|\.\d+")


def join_degrees_minutes(degrees_text, minutes_text, positive):
    """
    A latitude or longitude in decimal degrees from separate degrees and
    minutes fields and a hemisphere (positive: north or east). Neither field
    has a sign: the hemisphere gives it, so 0 and 30 in the south is -0.5.

    Returns:
        (value, None), or (None, reason) as parse_coordinate does.
    """
    degrees_text, minutes_text = degrees_text.strip(), minutes_text.strip()
    if not WHOLE.fullmatch(degrees_text):
        return None, (
            f"degrees '{degrees_text}' are not a whole number "
            "(write the rest as minutes)"
        )
    if not UNSIGNED.fullmatch(minutes_text):
        return None, f"minutes '{minutes_text}' are not a number"
    minutes = float(minutes_text)
    if minutes >= 60:
        return None, f"has {minutes:g} minutes; minutes must be below 60"
    value = int(degrees_text) + minutes / 60
    return (value if positive else -value), None


def _rounded_text(value, places):
    """value to at most `places` decimals, without trailing zeros: 30, 12.5."""
    text = f"{value:.{places}f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def degrees_minutes_texts(text):
    """
    The degrees, minutes and side (positive: north or east) to show for a
    position written either way, when the table is switched to degrees and
    minutes. Degrees and minutes are kept as written; decimal degrees are
    converted, to four decimals of a minute. Text that is not a position is
    kept in the degrees field, for the user to correct.
    """
    if _is_missing(text):
        return "", "", True
    text = str(text).strip()
    match = DEGREES_MINUTES.fullmatch(text)
    if match:
        sign, degrees, minutes = match.groups()
        return degrees, minutes, sign != "-"
    value, _ = parse_coordinate(text)
    if value is None:
        return text, "", True
    degrees, minutes, positive = split_degrees_minutes(value)
    return str(degrees), _rounded_text(minutes, 4), positive


def decimal_text(degrees, minutes, positive):
    """
    The decimal-degrees text for degrees and minutes fields, when the table
    is switched back: six decimals (about 0.1 m). Fields that are not a
    position are kept as "degrees minutes" text, for the user to correct.
    """
    degrees, minutes = degrees.strip(), minutes.strip()
    if not degrees and not minutes:
        return ""
    value, _ = join_degrees_minutes(degrees, minutes, positive)
    if value is None:
        return f"{'' if positive else '-'}{degrees} {minutes}".strip()
    return _rounded_text(value, 6)


def position_format(texts):
    """
    DM_FORMAT if every position given is written in degrees and minutes,
    else DECIMAL_FORMAT (also when they are mixed, or there are none): the
    format a table opens in, for the positions of a file.
    """
    given = [str(t).strip() for t in texts if not _is_missing(t)]
    if given and all(DEGREES_MINUTES.fullmatch(t) for t in given):
        return DM_FORMAT
    return DECIMAL_FORMAT


def to_degrees_minutes(df):
    """A table with COLUMNS as one with DM_COLUMNS, all text."""
    out = pd.DataFrame(index=df.index)
    for column, (degrees, minutes, side, positive, negative) in DM_PARTS.items():
        parts = [degrees_minutes_texts(v) for v in df[column]]
        out[degrees] = [d for d, _, _ in parts]
        out[minutes] = [m for _, m, _ in parts]
        out[side] = [positive if p else negative for _, _, p in parts]
    out[COLUMNS[2]] = df[COLUMNS[2]]
    return out[DM_COLUMNS]


def to_decimal(df):
    """A table with DM_COLUMNS as one with COLUMNS, positions as text."""
    out = pd.DataFrame(index=df.index)
    for column, (degrees, minutes, side, _, negative) in DM_PARTS.items():
        out[column] = [
            decimal_text(_as_text(d), _as_text(m), s != negative)
            for d, m, s in zip(df[degrees], df[minutes], df[side], strict=True)
        ]
    out[COLUMNS[2]] = df[COLUMNS[2]]
    return out


def _as_text(value):
    """A cell as text: "" when empty."""
    return "" if _is_missing(value) else str(value)


def _is_missing(value):
    """An empty cell: nothing, NaN, or only spaces."""
    if isinstance(value, str):
        return not value.strip()
    return value is None or pd.isna(value)


def check_rows(df):
    """
    Split a table into usable rows and the reasons the other rows are not.

    A row is usable when Latitude and Longitude are positions (decimal
    degrees or degrees and minutes, see parse_coordinate) on the globe and
    Distance (km) is a positive, finite number. Rows that are entirely empty
    (blank lines) are dropped without comment.

    Args:
        df (pd.DataFrame): A table with the columns in COLUMNS, or with
            DM_COLUMNS (positions as degrees, minutes and side, see
            join_degrees_minutes). Messages name the position either way.

    Returns:
        (kept, problems): kept is a copy of the usable rows with those columns
        as numbers; problems is a list of (index, reason) for each skipped
        row, where index is the row's label in df.
    """
    numbers = pd.DataFrame(index=df.index, columns=COLUMNS, dtype=float)
    dm = DM_COLUMNS[0] in df.columns
    # The side columns always hold a letter, so they do not make a row filled.
    texts = df.drop(columns=SIDE_COLUMNS, errors="ignore")
    blank = texts.apply(lambda col: col.map(_is_missing)).all(axis=1)
    problems = []
    for index in df.index[~blank]:
        reasons = []
        for column in COLUMNS:
            if column in LIMITS:
                if dm:
                    degrees, minutes, side, _, negative = DM_PARTS[column]
                    cells = [df.at[index, degrees], df.at[index, minutes]]
                    if all(_is_missing(c) for c in cells):
                        reasons.append(f"{column} is empty")
                        continue
                    positive = df.at[index, side] != negative
                    value, why = join_degrees_minutes(*map(_as_text, cells), positive)
                else:
                    raw = df.at[index, column]
                    if _is_missing(raw):
                        reasons.append(f"{column} is empty")
                        continue
                    value, why = parse_coordinate(raw)
                if value is None:
                    reasons.append(f"{column} {why}")
                    continue
                lo, hi = LIMITS[column]
                if not lo <= value <= hi:
                    reasons.append(f"{column} {value:g} is outside {lo} to {hi}")
            else:
                raw = df.at[index, column]
                if _is_missing(raw):
                    reasons.append(f"{column} is empty")
                    continue
                value = pd.to_numeric(raw, errors="coerce")
                if pd.isna(value) or not math.isfinite(value):
                    # pandas reads "inf" as a number; an infinite range is not one
                    reasons.append(f"{column} '{raw}' is not a number")
                    continue
                if value <= 0:
                    reasons.append(f"{column} {value:g} is not positive")
            numbers.at[index, column] = value
        if reasons:
            problems.append((index, "; ".join(reasons)))
    skipped = blank | df.index.isin([index for index, _ in problems])
    kept = df[~skipped].copy()
    kept[COLUMNS] = numbers[~skipped]
    return kept, problems


def describe_problems(problems, label):
    """
    The skipped rows as Markdown list lines, at most SHOWN_PROBLEMS of them.

    Args:
        problems: (index, reason) pairs from check_rows.
        label: turns an index into the name the user sees, e.g. "Line 5".
    """
    lines = [f"- {label(index)}: {reason}" for index, reason in problems]
    if len(lines) > SHOWN_PROBLEMS:
        hidden = len(lines) - SHOWN_PROBLEMS
        lines = [*lines[:SHOWN_PROBLEMS], f"- … and {hidden} more"]
    return "\n".join(lines)


def read_survey_csv(uploaded_file):
    """
    Read an uploaded CSV file, report rows that cannot be used, and return
    the usable rows as written in the file (None if there are none or a
    column is missing).

    Rows are reported by their line number in the file (the header is line
    1), so they can be found in a text editor or spreadsheet. Blank lines
    are kept while reading so that the numbering stays right. Positions are
    read as text, so degrees and minutes ("12 34.567") survive, and decimal
    degrees keep their digits as written.
    """
    df = pd.read_csv(
        uploaded_file,
        skip_blank_lines=False,
        dtype=dict.fromkeys(LIMITS, str),
    )
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        st.error(
            f"The CSV file must contain the columns: {', '.join(COLUMNS)}. "
            f"Missing: {', '.join(missing)}."
        )
        return None
    kept, problems = check_rows(df)
    if problems:
        total = len(kept) + len(problems)
        st.warning(
            f"{len(problems)} of {total} rows in {uploaded_file.name} were "
            "skipped:\n\n" + describe_problems(problems, lambda i: f"Line {i + 2}")
        )
    if kept.empty:
        st.error(f"No usable rows in {uploaded_file.name}.")
        return None
    return df.loc[kept.index].reset_index(drop=True)


def coordinates_as_text(df):
    """
    The table with Latitude and Longitude as text (None where empty), as the
    editor's text columns need: they accept degrees and minutes.
    """
    out = df.copy()
    for column in LIMITS:
        out[column] = out[column].map(
            lambda v: None if _is_missing(v) else v if isinstance(v, str) else repr(v)
        )
    return out


def depth_from_old_column(df):
    """
    The release depth (m) from an earlier-version table's per-row depth
    column (its median), or None if there is no such column.
    """
    if OLD_DEPTH_COLUMN not in df.columns:
        return None
    depths = pd.to_numeric(df[OLD_DEPTH_COLUMN], errors="coerce").dropna()
    depths = depths[depths > 0]
    return float(depths.median()) * 1000 if len(depths) else None


def load_example_data():
    """The three-range example survey (testdata/example_equator.json)."""
    return pd.DataFrame(
        {
            "Latitude": [-0.008671, -0.011590, 0.020340],
            "Longitude": [77.375983, 77.350592, 77.362718],
            "Distance (km)": [5.139, 5.202, 5.075],
        }
    )


def format_lat(lat):
    return f"{abs(lat):.6f}°{'N' if lat >= 0 else 'S'}"


def format_lon(lon):
    return f"{abs(lon):.6f}°{'E' if lon >= 0 else 'W'}"


def split_degrees_minutes(value):
    """
    Decimal degrees as (whole degrees, minutes, positive): -0.5 is
    (0, 30.0, False), half a degree south or west. The minutes are rounded to
    four decimals (about 0.2 m), the precision the app shows.
    """
    # Round the minutes first, so that 59.99999' becomes the next degree.
    minutes = round(abs(value) * 60, 4)
    degrees = int(minutes // 60)
    return degrees, minutes - degrees * 60, value >= 0


def _format_degrees_minutes(value, positive, negative):
    degrees, minutes, is_positive = split_degrees_minutes(value)
    return f"{degrees}°{minutes:07.4f}'{positive if is_positive else negative}"


def format_lat_dm(lat):
    """0°00.2170'N: four decimals of a minute, about 0.2 m, like six of a degree."""
    return _format_degrees_minutes(lat, "N", "S")


def format_lon_dm(lon):
    return _format_degrees_minutes(lon, "E", "W")


def results_table(fix, ranges_m):
    """Per-ship measured and predicted ranges, and the misfit in metres."""
    return pd.DataFrame(
        {
            "Ship": [f"{i + 1}" for i in range(len(ranges_m))],
            "Measured range (km)": [r / 1000 for r in ranges_m],
            "Predicted range (km)": [
                (r - res) / 1000
                for r, res in zip(ranges_m, fix.residuals_m, strict=True)
            ],
            # Adding 0.0 turns a rounded -0.0 into 0.0.
            "Misfit (m)": [round(float(res), 1) + 0.0 for res in fix.residuals_m],
        }
    )


def export_table(fix, range_sigma_m, warnings):
    ellipse = fix.error_ellipse(range_sigma_m)
    return pd.DataFrame(
        {
            "Latitude": [fix.lat],
            "Longitude": [fix.lon],
            "Depth (m)": [fix.depth_m],
            "Depth fitted": [fix.depth_fitted],
            "Sound-speed factor": [fix.sound_speed_factor],
            "RMS misfit (m)": [fix.rms_m],
            "Range error assumed (m)": [range_sigma_m],
            "95% ellipse semi-major (m)": [ellipse.semi_major_m],
            "95% ellipse semi-minor (m)": [ellipse.semi_minor_m],
            "95% ellipse azimuth (deg)": [ellipse.azimuth_deg],
            "Warnings": ["; ".join(w.code for w in warnings)],
        }
    )


GOOD_RADIUS = 1.5  # survey radius, as a multiple of the depth, worth steaming to

SURVEY_GUIDANCE = """
**1. Steam out to at least 1.5 times the depth.** A range error moves the
position by the slant range divided by the horizontal distance. At 0.4 times the
depth that is 2.7 times the range error; at 1.5 times the depth, only 1.2 times.
Going further gains little.

**2. Surround the release.** Take ranges from at least three directions,
ideally all round. Ranges from one side only leave the position poorly fixed
across the track, or even mirrored to the other side of it.

**3. Add a range from nearly overhead if the depth is uncertain.** It
measures the depth almost directly. Tick "Fit the depth from the ranges": a
rough depth, such as the charted one, is then enough. At a deployment, take
the range once the mooring has landed, when repeated ranges stop changing, and
note the ship's position then. On its own it cannot find the mooring.

**4. Enter the transducer's position, not the GPS antenna's.** On many ships
the antenna is tens of metres from the transducer. Measure the offset
(forward and to starboard) and correct for it, or have the ship's system
report the transducer's position.

**5. Note the position at the moment of each ping.** The sound takes about
6 s to reach a release at 4500 m and come back. Stop the ship, or log the
position at the ping time: a position written down a minute later may be
tens of metres away.

**6. Set the typical range error** in the sidebar to what your deck unit
achieves, usually a few metres. It sets the size of the error ellipse.
"""


# The pictures come with the package, so they show offline. They are drawn by
# docs/images/make_survey_images.py: file, caption, and a description for
# screen readers.
IMAGES = Path(__file__).resolve().parent / "images"
SURVEY_IMAGES = [
    (
        "survey_deployment.png",
        "At deployment: enter the anchor-drop position and the release "
        "depth. Not to scale.",
        "Side view of a deployment. The ship is at the anchor-drop position; "
        "the mooring lands a few hundred metres away. You enter the anchor-drop "
        "position and the release depth: echo-sounder water depth minus the "
        "release's height above the seabed minus the transducer's depth below "
        "the surface. A slant range from here, after landing, is optional.",
    ),
    (
        "survey_recovery.png",
        "Before recovery: range from all round. Not to scale.",
        "Four ship positions around the anchor drop, about 1.5 times the depth "
        "away. You enter the latitude, longitude and slant range at each; the "
        "app finds the release where the ranges meet, away from the anchor "
        "drop. At least 3 positions, 4 or more to check the result.",
    ),
]


def show_survey_images():
    """The two survey pictures, side by side (one above the other if narrow)."""
    for column, (name, caption, alt) in zip(st.columns(2), SURVEY_IMAGES, strict=True):
        column.image(IMAGES / name, caption=caption, alt=alt, width="stretch")


def horizontal_distances_m(fix, lats, lons):
    """Horizontal distance (m) from the release to each ship position."""
    frame = LocalFrame(fix.lat, fix.lon)
    distances = []
    for lat, lon in zip(lats, lons, strict=True):
        east, north, _ = frame.to_local(lat, lon)
        distances.append(math.hypot(east, north))
    return distances


def radius_advice(fix, lats, lons):
    """
    A note for next time when the ships were mostly close to the release,
    or None. Uses the median ship distance, so one deliberate range from
    overhead does not set it off.
    """
    distances = sorted(horizontal_distances_m(fix, lats, lons))
    n = len(distances)
    median = (distances[(n - 1) // 2] + distances[n // 2]) / 2
    ratio = median / fix.depth_m
    if ratio >= GOOD_RADIUS:
        return None
    magnification = math.sqrt(1 + 1 / ratio**2) if ratio > 0 else math.inf
    good = math.sqrt(1 + 1 / GOOD_RADIUS**2)
    return (
        f"The ships were typically {ratio:.1f} times the depth from the release "
        f"(horizontally), so each range error moved the position about "
        f"{magnification:.1f} times as far. From {GOOD_RADIUS:g} times the depth or "
        f"more it would be about {good:.1f} times. See *Survey guidance*."
    )


def show_results(fix, lats, lons, ranges_m, anchor, range_sigma_m, view):
    """Everything shown after a successful calculation."""
    st.subheader("Results")
    cols = st.columns(4)
    cols[0].metric("Estimated Latitude", format_lat(fix.lat))
    cols[1].metric("Estimated Longitude", format_lon(fix.lon))
    cols[2].metric(
        "Depth (fitted)" if fix.depth_fitted else "Depth (given)",
        f"{fix.depth_m:.0f} m",
    )
    cols[3].metric(
        "RMS misfit",
        f"{fix.rms_m:.1f} m",
        help="Typical difference between measured and predicted ranges.",
    )
    st.caption(
        f"In degrees and minutes: {format_lat_dm(fix.lat)}, {format_lon_dm(fix.lon)}"
    )
    if anchor is not None:
        east, north, _ = LocalFrame(*anchor).to_local(fix.lat, fix.lon)
        st.metric("Distance from anchor drop", f"{math.hypot(east, north):.0f} m")

    if fix.depth_fitted:
        st.write(
            f"Fitted depth: {fix.depth_m:.0f} m ± "
            f"{1.96 * fix.depth_sigma_m(range_sigma_m):.0f} m (95%)."
        )
    if fix.sound_speed_fitted:
        k = fix.sound_speed_factor
        st.write(
            f"Sound-speed factor k = {k:.4f} ± "
            f"{1.96 * fix.sound_speed_sigma(range_sigma_m):.4f} (95%): measured "
            f"ranges are {abs(k - 1) * 100:.2f}% {'long' if k > 1 else 'short'}. "
            f"If the deck unit assumed 1500 m/s, the mean sound speed was about "
            f"{1500 / k:.0f} m/s."
        )

    ellipse = fix.error_ellipse(range_sigma_m)
    if math.isfinite(ellipse.semi_major_m):
        st.write(
            f"**95% error ellipse** (for {range_sigma_m:g} m range errors): "
            f"{2 * ellipse.semi_major_m:.0f} m by {2 * ellipse.semi_minor_m:.0f} m, "
            f"long axis towards {ellipse.azimuth_deg:.0f}°."
        )
    else:
        st.error("The ranges do not determine the position in every direction.")
    if not fix.converged:
        st.warning(
            "The solver stopped before settling on a position; treat the result "
            "with caution."
        )
    warnings = geometry_warnings(fix, range_sigma_m)
    for w in warnings:
        st.warning(w.message)
    advice = radius_advice(fix, lats, lons)
    if advice:
        st.info(advice)

    worst = max(abs(float(r)) for r in fix.residuals_m)
    st.dataframe(
        results_table(fix, ranges_m),
        hide_index=True,
        alt=f"Measured and predicted range for each of {len(ranges_m)} ships; "
        f"the largest misfit is {worst:.1f} m.",
    )

    # A map that fails to draw must not take the results or the export with it.
    st.subheader("Map" if view == "Map" else "3D view")
    try:
        if view == "Map":
            st.pyplot(
                survey_map(
                    lats,
                    lons,
                    ranges_m,
                    fix,
                    anchor=anchor,
                    range_sigma_m=range_sigma_m,
                ),
                alt=f"Map: the range circles of {len(lats)} ship positions cross "
                f"at the fix, {format_lat(fix.lat)} {format_lon(fix.lon)}.",
            )
        else:
            # Fills the page width: the default for charts.
            st.plotly_chart(
                survey_3d(lats, lons, ranges_m, fix, anchor=anchor),
                alt=f"3-D view: slant ranges from {len(lats)} ship positions meet "
                f"at the release, {fix.depth_m:.0f} m below "
                f"{format_lat(fix.lat)} {format_lon(fix.lon)}.",
            )
    except Exception as e:
        st.error(
            f"The {view.lower()} could not be drawn ({e}). The results are not affected."
        )

    st.subheader("Export")
    st.download_button(
        label="Download results as CSV",
        data=export_table(fix, range_sigma_m, warnings).to_csv(index=False),
        file_name="release_position.csv",
        mime="text/csv",
    )


# Streamlit forgets a widget's value while the widget is not drawn (anchor
# unticked, or longitude hidden until the latitude is valid). persist_state
# would keep it on Streamlit 1.68 but not on 1.65, the last release for
# Python 3.10, so each anchor field keeps a copy under "kept-<key>" itself.


def _restored(key):
    """`key`, with its kept value put back if Streamlit forgot it."""
    state = st.session_state
    if key not in state and f"kept-{key}" in state:
        state[key] = state[f"kept-{key}"]
    return key


def _keep(key, value):
    """Remember an anchor field's value for when it is drawn again."""
    st.session_state[f"kept-{key}"] = value
    return value


def _anchor_get(key, default=""):
    """An anchor field's value, drawn or not."""
    state = st.session_state
    return state.get(key, state.get(f"kept-{key}", default))


def _anchor_set(key, value):
    """Set an anchor field's value, drawn or not."""
    st.session_state[key] = _keep(key, value)


def anchor_input(position_format):
    """
    The anchor-drop position from its fields, in the table's position format,
    or None (with a message) until both coordinates are valid.
    """
    position = []
    for column, example in (("Latitude", "12.576117"), ("Longitude", "-77.375983")):
        if position_format == DM_FORMAT:
            *_, positive, negative = DM_PARTS[column]
            key = f"anchor-{column}"
            st.session_state.setdefault(_restored(f"{key}-side"), positive)
            with st.container(horizontal=True, vertical_alignment="bottom"):
                degrees_text = st.text_input(
                    f"{column} (°)",
                    placeholder="e.g. 12",
                    key=_restored(f"{key}-deg"),
                    help="Whole degrees, without a sign.",
                )
                minutes_text = st.text_input(
                    "Minutes (')",
                    placeholder="e.g. 34.567",
                    key=_restored(f"{key}-min"),
                    help="Minutes, below 60.",
                )
                side = st.segmented_control(
                    f"{column} hemisphere",
                    [positive, negative],
                    key=f"{key}-side",
                    required=True,
                    label_visibility="collapsed",
                )
            _keep(f"{key}-deg", degrees_text)
            _keep(f"{key}-min", minutes_text)
            _keep(f"{key}-side", side)
            if not degrees_text.strip() and not minutes_text.strip():
                return None
            value, why = join_degrees_minutes(
                degrees_text, minutes_text, side == positive
            )
        else:
            text = _keep(
                f"anchor-{column}",
                st.text_input(
                    column,
                    placeholder=f"e.g. {example}",
                    key=_restored(f"anchor-{column}"),
                    help="Decimal degrees; minus for south or west.",
                ),
            )
            if not text.strip():
                return None
            value, why = parse_coordinate(text)
        lo, hi = LIMITS[column]
        if value is None:
            st.error(f"Anchor {column.lower()} {why}.")
            return None
        if not lo <= value <= hi:
            st.error(f"Anchor {column.lower()} {value:g} is outside {lo} to {hi}.")
            return None
        position.append(value)
    return tuple(position)


def _anchor_to_format(position_format):
    """Convert the anchor-drop fields to `position_format`, before they are drawn."""
    for column, (_, _, _, positive, negative) in DM_PARTS.items():
        key = f"anchor-{column}"
        if position_format == DM_FORMAT:
            degrees, minutes, is_positive = degrees_minutes_texts(_anchor_get(key))
            _anchor_set(f"{key}-deg", degrees)
            _anchor_set(f"{key}-min", minutes)
            _anchor_set(f"{key}-side", positive if is_positive else negative)
        else:
            _anchor_set(
                key,
                decimal_text(
                    _anchor_get(f"{key}-deg"),
                    _anchor_get(f"{key}-min"),
                    _anchor_get(f"{key}-side", positive) != negative,
                ),
            )


def _start_table(table, source):
    """Show `table` (COLUMNS, positions as text) in the editor from scratch."""
    state = st.session_state
    table = coordinates_as_text(table[COLUMNS])
    if state["position-format"] == DM_FORMAT:
        table = to_degrees_minutes(table)
    state["table"] = table
    state["table-source"] = source
    state["table-version"] = state.get("table-version", 0) + 1  # a new editor


def _switch_format():
    """
    on_change of the format control: convert the table as edited so far, and
    the anchor-drop position, to the new format.
    """
    state = st.session_state
    new_format = state["position-format"]
    convert = to_degrees_minutes if new_format == DM_FORMAT else to_decimal
    state["table"] = convert(state["edited-table"])
    state["table-version"] += 1  # the editor starts again from the new table
    _anchor_to_format(new_format)


def _last_side(table, column, fallback):
    """The side letter of the table's last row, for new rows to start with."""
    if column in table.columns and len(table) and table[column].iloc[-1]:
        return table[column].iloc[-1]
    return fallback


def table_column_config(position_format, table):
    """The editor's columns for the position format."""
    distance = st.column_config.NumberColumn(
        "Slant range (km)",
        min_value=0.0,
        format="%.3f",
        help="Measured slant range from the transducer to the release",
    )
    if position_format == DECIMAL_FORMAT:
        # Text, not numbers, so a file's "12 34.567" also shows as written.
        return {
            "Latitude": st.column_config.TextColumn(
                "Latitude",
                help="Ship (transducer) latitude in decimal degrees (12.576117); "
                "minus for south",
            ),
            "Longitude": st.column_config.TextColumn(
                "Longitude",
                help="Ship (transducer) longitude in decimal degrees (77.375983); "
                "minus for west",
            ),
            "Distance (km)": distance,
        }
    config = {"Distance (km)": distance}
    for column, (degrees, minutes, side, positive, negative) in DM_PARTS.items():
        word = column.lower()
        config[degrees] = st.column_config.TextColumn(
            f"{column[:3]} (°)", help=f"Ship (transducer) {word}: whole degrees"
        )
        config[minutes] = st.column_config.TextColumn(
            f"{column[:3]} (')", help=f"Ship (transducer) {word}: minutes, below 60"
        )
        config[side] = st.column_config.SelectboxColumn(
            side,
            options=[positive, negative],
            required=True,
            default=_last_side(table, side, positive),
            help=f"Hemisphere of the {word}",
        )
    return config


def main():
    """The Streamlit page."""
    st.set_page_config(
        page_title="Release finder",
        page_icon="🌊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.title("Release finder")
    st.markdown(
        "Locate an acoustic release on the seafloor from slant ranges measured "
        "at several ship positions. Works offline."
    )
    with st.expander("Survey guidance: how to take good ranges"):
        show_survey_images()
        st.markdown(SURVEY_GUIDANCE)

    with st.sidebar:
        st.header("Data")
        use_example = st.checkbox("Use example data", value=True)
        df = (
            load_example_data()
            if use_example
            else pd.DataFrame({c: [None] for c in COLUMNS})
        )
        source = "example" if use_example else "empty"
        default_depth = EXAMPLE_DEPTH_M if use_example else 4000.0

        file_format = None
        uploaded_file = st.file_uploader("Upload CSV file", type=["csv"])
        if uploaded_file is not None:
            try:
                validated = read_survey_csv(uploaded_file)
                if validated is not None:
                    df = validated[COLUMNS]
                    source = f"{uploaded_file.name}-{uploaded_file.size}"
                    file_format = position_format([*df["Latitude"], *df["Longitude"]])
                    old_depth = depth_from_old_column(validated)
                    if old_depth is not None:
                        default_depth = old_depth
                        st.info(
                            f"Release depth set to {old_depth:.0f} m from the "
                            f"file's '{OLD_DEPTH_COLUMN}' column."
                        )
            except Exception as e:
                st.error(f"Error loading CSV file: {e!s}")

        # New data replaces the table; a file also sets the position format
        # (degrees and minutes if all its positions are written that way).
        state = st.session_state
        state.setdefault("position-format", DECIMAL_FORMAT)
        if state.get("table-source") != source:
            if file_format is not None and file_format != state["position-format"]:
                state["position-format"] = file_format
                _anchor_to_format(file_format)
            _start_table(df, source)
        position_format_now = st.segmented_control(
            "Positions in",
            [DECIMAL_FORMAT, DM_FORMAT],
            key="position-format",
            required=True,
            on_change=_switch_format,
            help="Degrees and minutes are typed in separate columns, with N/S "
            "and E/W, as a GPS shows them.",
        )

        st.header("Release depth")
        depth_m = st.number_input(
            "Depth of the release below the transducer (m)",
            min_value=1.0,
            value=default_depth,
            step=1.0,
            format="%.0f",
            key=f"depth-{source}",  # a new file resets the default
            help="Water depth minus the release's height above the seabed minus "
            "the transducer's depth below the surface.",
        )
        fit_depth = st.checkbox(
            "Fit the depth from the ranges",
            help="Needs at least 3 ranges, and a 4th to check the result. The "
            "depth above is then only a starting guess.",
        )

        st.header("Options")
        range_sigma_m = st.number_input(
            "Typical range error (m)",
            min_value=0.1,
            value=5.0,
            step=0.5,
            help="The random error of one slant range. Sets the size of the "
            "error ellipse and the geometry warnings.",
        )
        fit_sound_speed = st.checkbox(
            "Fit a sound-speed factor",
            help="For a deck unit whose assumed sound speed is off. Needs at "
            "least 4 ranges (5 when the depth is fitted too).",
        )

        anchor = None
        if st.checkbox("Anchor-drop position"):
            anchor = anchor_input(position_format_now)

        view = st.radio("View", ["Map", "3D view"])
        calculate_pressed = st.button("Calculate position", type="primary")

    st.subheader("Ship positions and ranges")
    table = st.session_state["table"]
    edited_df = st.data_editor(
        table,
        key=f"editor-{st.session_state['table-version']}",
        num_rows="dynamic",  # fills the page width by default
        alt="Ship positions and measured slant ranges, one row per ping.",
        column_config=table_column_config(position_format_now, table),
    )
    # Kept for the format switch, which converts the table as edited. The
    # editor's input stays st.session_state["table"], never this.
    st.session_state["edited-table"] = edited_df

    rows, problems = check_rows(edited_df)
    if problems:
        st.warning(
            "These rows are left out:\n\n"
            + describe_problems(problems, lambda i: f"Row {i + 1}")
        )
    needed = ranges_needed(fit_depth, fit_sound_speed)
    if len(rows) < needed:
        st.warning(f"At least {needed} complete rows are needed with these options.")
    elif calculate_pressed:
        lats = list(rows["Latitude"])
        lons = list(rows["Longitude"])
        ranges_m = [r * 1000 for r in rows["Distance (km)"]]
        try:
            fix = locate(
                lats,
                lons,
                ranges_m,
                depth_m=depth_m,
                fit_depth=fit_depth,
                fit_sound_speed=fit_sound_speed,
            )
        except Exception as e:
            st.error(f"Error in calculation: {e!s}")
        else:
            show_results(fix, lats, lons, ranges_m, anchor, range_sigma_m, view)

    with st.expander("About this tool"):
        st.markdown("""
        ### How it works

        The tool finds the seafloor position whose distances to the ship
        positions best match the measured slant ranges (least squares). It
        works in metres in an exact local frame, fits the slant ranges
        directly, and reports how certain the answer is (the error ellipse)
        and whether the survey layout is weak (warnings). It needs no
        internet connection.

        Check the warnings and the error ellipse before trusting a result.
        """)


def entry_point():
    """Entry point for the application."""
    main()


if __name__ == "__main__":
    entry_point()
