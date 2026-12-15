"""Run the Streamlit app headlessly on its built-in example data."""

import io
from pathlib import Path

import pytest

import releasefinder

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

APP = Path(releasefinder.__file__).with_name("app.py")
TESTDATA = Path(__file__).resolve().parents[2] / "testdata"


def run_example(view="Map"):
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    at.sidebar.radio[0].set_value(view).run()
    at.sidebar.button[0].click().run()
    return at


@pytest.mark.parametrize("view", ["Map", "3D view"])
def test_example_calculation_runs_offline(view, no_network):
    at = run_example(view)

    assert not at.exception
    assert not at.error
    assert not at.warning  # the example survey has good geometry
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Estimated Latitude"] == "0.003617°N"
    assert metrics["Estimated Longitude"] == "77.362780°E"
    assert metrics["Depth (given)"] == "4744 m"
    assert metrics["RMS misfit"] == "12.6 m"


def test_anchor_in_degrees_and_minutes(no_network):
    """
    testdata's anchor drop (0.0006, 77.3616) typed in degrees and minutes:
    the distance is testdata's 358.6 m, and the fix is shown in both formats.
    """
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    next(
        c for c in at.sidebar.checkbox if c.label == "Anchor-drop position"
    ).check().run()
    at.sidebar.text_input(key="anchor-Latitude").input("0 00.036").run()
    at.sidebar.text_input(key="anchor-Longitude").input("77 21.696").run()
    at.sidebar.button[0].click().run()

    assert not at.exception and not at.error
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Distance from anchor drop"] == "359 m"
    assert any("0°00.2170'N, 77°21.7668'E" in c.value for c in at.caption)


def switch_format(at, position_format):
    at.sidebar.button_group(key="position-format").set_value(position_format).run()


def test_the_format_switch_converts_the_table_and_keeps_the_fix(no_network):
    """Degrees and minutes give the example's fix, and convert back."""
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    switch_format(at, "Degrees and minutes")
    table = at.session_state["table"]
    assert list(table.columns[:3]) == ["Lat deg", "Lat min", "N/S"]
    assert list(table.iloc[0, :6]) == ["0", "0.5203", "S", "77", "22.559", "E"]
    at.sidebar.button[0].click().run()

    assert not at.exception and not at.error
    metrics = {m.label: m.value for m in at.metric}
    # The same fix as in decimal degrees (0.003617°N 77.362780°E) within
    # 0.2 m: the ship positions were rounded to 4 decimals of a minute.
    assert float(metrics["Estimated Latitude"][:-2]) == pytest.approx(
        0.003617, abs=2e-6
    )
    assert float(metrics["Estimated Longitude"][:-2]) == pytest.approx(
        77.362780, abs=2e-6
    )

    switch_format(at, "Decimal degrees")
    # Within the last digit (see "Known issues" in README.md).
    assert list(at.session_state["table"]["Latitude"]) == [
        "-0.008672",
        "-0.01159",
        "0.02034",
    ]


def test_anchor_fields_follow_the_format(no_network):
    """The anchor drop typed in degrees and minutes, then switched to decimal."""
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    switch_format(at, "Degrees and minutes")
    next(
        c for c in at.sidebar.checkbox if c.label == "Anchor-drop position"
    ).check().run()
    at.sidebar.text_input(key="anchor-Latitude-deg").input("0").run()
    at.sidebar.text_input(key="anchor-Latitude-min").input("00.036").run()
    at.sidebar.text_input(key="anchor-Longitude-deg").input("77").run()
    at.sidebar.text_input(key="anchor-Longitude-min").input("21.696").run()
    at.sidebar.button[0].click().run()

    assert not at.exception and not at.error
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Distance from anchor drop"] == "359 m"

    switch_format(at, "Decimal degrees")
    assert at.sidebar.text_input(key="anchor-Latitude").value == "0.0006"
    assert at.sidebar.text_input(key="anchor-Longitude").value == "77.3616"


def test_a_southern_anchor_in_degrees_and_minutes():
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    switch_format(at, "Degrees and minutes")
    next(
        c for c in at.sidebar.checkbox if c.label == "Anchor-drop position"
    ).check().run()
    at.sidebar.text_input(key="anchor-Latitude-deg").input("12.5").run()
    at.sidebar.text_input(key="anchor-Latitude-min").input("0").run()
    assert any(
        "Anchor latitude degrees '12.5' are not a whole number" in e.value
        for e in at.sidebar.error
    )
    at.sidebar.text_input(key="anchor-Latitude-deg").input("0").run()
    at.sidebar.text_input(key="anchor-Latitude-min").input("30").run()
    at.sidebar.button_group(key="anchor-Latitude-side").set_value("S").run()
    switch_format(at, "Decimal degrees")
    assert at.sidebar.text_input(key="anchor-Latitude").value == "-0.5"


def test_the_anchor_survives_being_unticked():
    """
    Unticking "Anchor-drop position" hides its fields; ticking it again
    brings back what was typed, also after switching the format meanwhile.
    """
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()

    def anchor_box():
        return next(c for c in at.sidebar.checkbox if c.label == "Anchor-drop position")

    anchor_box().check().run()
    at.sidebar.text_input(key="anchor-Latitude").input("-0.5").run()
    anchor_box().uncheck().run()
    anchor_box().check().run()
    assert at.sidebar.text_input(key="anchor-Latitude").value == "-0.5"

    anchor_box().uncheck().run()
    switch_format(at, "Degrees and minutes")
    anchor_box().check().run()
    assert at.sidebar.text_input(key="anchor-Latitude-deg").value == "0"
    assert at.sidebar.text_input(key="anchor-Latitude-min").value == "30"
    assert at.sidebar.button_group(key="anchor-Latitude-side").value == "S"

    # The longitude is hidden while the latitude is empty, and comes back.
    switch_format(at, "Decimal degrees")
    at.sidebar.text_input(key="anchor-Longitude").input("77.5").run()
    at.sidebar.text_input(key="anchor-Latitude").input("").run()
    at.sidebar.text_input(key="anchor-Latitude").input("1").run()
    assert at.sidebar.text_input(key="anchor-Longitude").value == "77.5"


def tick(at, label):
    next(c for c in at.sidebar.checkbox if c.label.startswith(label)).check().run()


def test_fitting_sound_speed_needs_four_rows():
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    tick(at, "Fit a sound-speed")
    assert any("At least 4 complete rows" in w.value for w in at.warning)


def test_depth_fitted_from_the_three_example_ranges():
    """Three ranges are enough, with a warning that nothing checks them."""
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    tick(at, "Fit the depth")
    assert not at.warning
    at.sidebar.button[0].click().run()
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Depth (fitted)"] == "4730 m"
    assert metrics["RMS misfit"] == "0.0 m"
    assert [w.value.split(" are")[0] for w in at.warning] == ["Three ranges"]


def test_tiny_misfits_are_not_shown_as_minus_zero():
    from types import SimpleNamespace

    from releasefinder.app import results_table

    table = results_table(SimpleNamespace(residuals_m=[-1e-9, -1.24]), [5000, 5000])
    assert [str(m) for m in table["Misfit (m)"]] == ["0.0", "-1.2"]


def test_depth_from_an_earlier_version_csv():
    import pandas as pd

    from releasefinder.app import depth_from_old_column

    old = pd.DataFrame({"Depth (km)": [4.7, 4.8, None, 0.0]})
    assert depth_from_old_column(old) == pytest.approx(4750.0)
    assert depth_from_old_column(pd.DataFrame({"Latitude": [0.0]})) is None


# A CSV file with one usable row and one of each kind of problem. The header
# is line 1; line 4 is blank and should be passed over without comment.
MESSY_CSV = b"""Latitude,Longitude,Distance (km)
0.01,77.36,4.76
95,77.36,4.76

0.01,,4.76
north,77.36,4.76
0.01,200,-1
"""


def test_check_rows_gives_a_reason_for_each_skipped_row():
    import pandas as pd

    from releasefinder.app import check_rows

    df = pd.read_csv(io.BytesIO(MESSY_CSV), skip_blank_lines=False)
    kept, problems = check_rows(df)

    assert list(kept.index) == [0]
    assert kept["Latitude"].dtype == float  # text columns become numbers
    assert problems == [
        (1, "Latitude 95 is outside -90 to 90"),
        (3, "Longitude is empty"),
        (4, "Latitude 'north' is not a position (write 12.5761 or 12 34.567)"),
        (5, "Longitude 200 is outside -180 to 180; Distance (km) -1 is not positive"),
    ]


def test_infinite_values_are_not_numbers():
    """pandas reads "inf" as a number; an infinite range must not be kept."""
    import pandas as pd

    from releasefinder.app import check_rows

    csv = b"Latitude,Longitude,Distance (km)\n0.01,77.36,inf\n0.01,-inf,4.76\n"
    df = pd.read_csv(io.BytesIO(csv), skip_blank_lines=False)
    kept, problems = check_rows(df)

    assert kept.empty
    assert problems == [
        (0, "Distance (km) 'inf' is not a number"),
        (1, "Longitude '-inf' is not a position (write 12.5761 or 12 34.567)"),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12.576117", 12.576117),  # decimal degrees
        ("12 34.567", 12 + 34.567 / 60),  # degrees and minutes
        ("-12 34.567", -(12 + 34.567 / 60)),  # minus: south or west
        ("-0 30", -0.5),  # the sign of -0 degrees is not lost
        ("  7   05.5 ", 7 + 5.5 / 60),  # any spaces
        ("+3 0", 3.0),
        ("12 .5", 12 + 0.5 / 60),
        (12.5, 12.5),  # a number from a numeric column
    ],
)
def test_parse_coordinate_reads_both_formats(text, expected):
    from releasefinder.app import parse_coordinate

    value, why = parse_coordinate(text)
    assert why is None
    assert value == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("12 75", "'12 75' has 75 minutes; minutes must be below 60"),
        ("12 60", "'12 60' has 60 minutes; minutes must be below 60"),
        ("12.5 30", "'12.5 30' is not a position"),  # degrees must be whole
        ("12°34.567'N", "is not a position"),  # no symbols (phone keypads)
        ("12 34 56", "is not a position"),  # no seconds
        ("12 -3", "is not a position"),
        ("north", "is not a position (write 12.5761 or 12 34.567)"),
    ],
)
def test_parse_coordinate_explains_what_it_cannot_read(text, reason):
    from releasefinder.app import parse_coordinate

    value, why = parse_coordinate(text)
    assert value is None
    assert reason in why


def test_degrees_and_minutes_are_shown_like_a_gps():
    from releasefinder.app import format_lat_dm, format_lon_dm

    assert format_lat_dm(-0.003617) == "0°00.2170'S"
    assert format_lon_dm(77.36278) == "77°21.7668'E"
    assert format_lon_dm(-0.5) == "0°30.0000'W"
    # 59.99999' rounds to the next degree, not to 60.0000'.
    assert format_lat_dm(10.9999999) == "11°00.0000'N"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (12 + 34.567 / 60, (12, 34.567, True)),
        (-0.5, (0, 30.0, False)),  # south or west of zero keeps its side
        (-77.25, (77, 15.0, False)),
        (10.9999999, (11, 0.0, True)),  # 59.99999' carries to the next degree
        (0.0, (0, 0.0, True)),
    ],
)
def test_split_degrees_minutes(value, expected):
    from releasefinder.app import split_degrees_minutes

    degrees, minutes, positive = split_degrees_minutes(value)
    assert (degrees, positive) == expected[::2]
    assert minutes == pytest.approx(expected[1], abs=1e-9)


@pytest.mark.parametrize(
    ("degrees", "minutes", "positive", "expected"),
    [
        ("12", "34.567", True, 12 + 34.567 / 60),
        ("0", "30", False, -0.5),  # the equator case: no -0 needed
        (" 7 ", " 05.5 ", True, 7 + 5.5 / 60),
        ("12", ".5", False, -(12 + 0.5 / 60)),
        ("180", "0", False, -180.0),
    ],
)
def test_join_degrees_minutes(degrees, minutes, positive, expected):
    from releasefinder.app import join_degrees_minutes

    value, why = join_degrees_minutes(degrees, minutes, positive)
    assert why is None
    assert value == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize(
    ("degrees", "minutes", "reason"),
    [
        ("12.5", "30", "degrees '12.5' are not a whole number"),
        ("-12", "30", "degrees '-12' are not a whole number"),  # the toggle signs
        ("", "30", "degrees '' are not a whole number"),
        ("12", "-3", "minutes '-3' are not a number"),
        ("12", "", "minutes '' are not a number"),
        ("12", "60", "has 60 minutes; minutes must be below 60"),
    ],
)
def test_join_degrees_minutes_explains_what_it_cannot_read(degrees, minutes, reason):
    from releasefinder.app import join_degrees_minutes

    value, why = join_degrees_minutes(degrees, minutes, True)
    assert value is None
    assert reason in why


def test_switching_format_keeps_positions_to_a_tenth_of_a_metre():
    """Decimal → degrees and minutes → decimal, as when the switch is flipped."""
    import random

    from releasefinder.app import join_degrees_minutes, split_degrees_minutes

    rng = random.Random(1)
    for _ in range(10_000):
        value = rng.uniform(-180, 180)
        degrees, minutes, positive = split_degrees_minutes(value)
        back, why = join_degrees_minutes(str(degrees), f"{minutes:.4f}", positive)
        assert why is None
        # Half of 0.0001 minute is 1/1 200 000 of a degree: under 0.1 m.
        assert abs(back - value) <= 0.5e-4 / 60 + 1e-12


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12 34.567", ("12", "34.567", True)),  # degrees and minutes as written
        ("-0 30", ("0", "30", False)),
        ("-0.5", ("0", "30", False)),  # decimal degrees converted
        (12 + 34.567 / 60, ("12", "34.567", True)),  # a number cell
        ("10.9999999", ("11", "0", True)),
        ("", ("", "", True)),
        (None, ("", "", True)),
        ("north", ("north", "", True)),  # kept for the user to correct
        ("12 75", ("12", "75", True)),  # kept, and still reported
    ],
)
def test_degrees_minutes_texts(text, expected):
    from releasefinder.app import degrees_minutes_texts

    assert degrees_minutes_texts(text) == expected


@pytest.mark.parametrize(
    ("degrees", "minutes", "positive", "expected"),
    [
        ("12", "34.567", True, "12.576117"),  # six decimals
        ("0", "30", False, "-0.5"),
        ("180", "0", False, "-180"),
        ("0", "0.00001", False, "0"),  # rounds to zero: no "-0"
        ("", "", False, ""),
        ("12.5", "30", True, "12.5 30"),  # kept for the user to correct
        ("12", "", False, "-12"),
    ],
)
def test_decimal_text(degrees, minutes, positive, expected):
    from releasefinder.app import decimal_text

    assert decimal_text(degrees, minutes, positive) == expected


def test_switching_back_and_forth_settles_at_once():
    """After one switch each way the texts stop changing (no creeping digits)."""
    import random

    from releasefinder.app import decimal_text, degrees_minutes_texts

    rng = random.Random(2)
    for _ in range(10_000):
        text = f"{rng.uniform(-180, 180):.6f}"
        once = decimal_text(*degrees_minutes_texts(text))
        # The last digit may move by one (0.1 m), as minutes have 4 decimals.
        assert abs(float(once) - float(text)) <= 1e-6 + 1e-12
        assert decimal_text(*degrees_minutes_texts(once)) == once


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (["12 34.567", "-0 30", None, ""], "Degrees and minutes"),
        (["12 34.567", "12.5"], "Decimal degrees"),  # mixed
        (["12.5", "-77.25"], "Decimal degrees"),
        ([None, ""], "Decimal degrees"),  # nothing to go by
    ],
)
def test_position_format(texts, expected):
    from releasefinder.app import position_format

    assert position_format(texts) == expected


def test_check_rows_gives_the_same_stations_in_both_layouts():
    from releasefinder.app import (
        check_rows,
        coordinates_as_text,
        load_example_data,
        to_decimal,
        to_degrees_minutes,
    )

    decimal = coordinates_as_text(load_example_data())
    dm = to_degrees_minutes(decimal)
    assert list(dm.columns) == [
        "Lat deg", "Lat min", "N/S", "Lon deg", "Lon min", "E/W", "Distance (km)"
    ]  # fmt: skip
    assert list(dm.iloc[0]) == ["0", "0.5203", "S", "77", "22.559", "E", 5.139]
    kept_decimal, _ = check_rows(decimal)
    kept_dm, problems = check_rows(dm)
    assert problems == []
    for column in ["Latitude", "Longitude", "Distance (km)"]:
        assert list(kept_dm[column]) == pytest.approx(
            list(kept_decimal[column]), abs=1e-6
        )
    # And back: within the last digit (-0.008671 comes back as -0.008672,
    # 0.1 m away, since 0.52026' was shown as 0.5203'), then no more change.
    back = to_decimal(dm)
    assert back.at[0, "Latitude"] == "-0.008672"
    for column in ["Latitude", "Longitude"]:
        assert list(map(float, back[column])) == pytest.approx(
            list(map(float, decimal[column])), abs=1e-6 + 1e-12
        )
    assert to_decimal(to_degrees_minutes(back)).equals(back)


def test_check_rows_explains_degrees_and_minutes_rows():
    import pandas as pd

    from releasefinder.app import check_rows

    df = pd.DataFrame(
        {
            "Lat deg": ["0", "12.5", "", "", "95"],
            "Lat min": ["30", "0", "", "", "0"],
            "N/S": ["S", "N", "N", "S", "N"],  # a side alone is a blank row
            "Lon deg": ["77", "77", "", "", "77"],
            "Lon min": ["22.559", "60", "", "", "0"],
            "E/W": ["E", "E", "E", "W", "E"],
            "Distance (km)": [5.0, 5.0, None, 5.0, 5.0],
        }
    )
    kept, problems = check_rows(df)
    assert list(kept["Latitude"]) == [-0.5]
    assert problems == [
        (
            1,
            "Latitude degrees '12.5' are not a whole number (write the rest as "
            "minutes); Longitude has 60 minutes; minutes must be below 60",
        ),
        (3, "Latitude is empty; Longitude is empty"),
        (4, "Latitude 95 is outside -90 to 90"),
    ]


def test_check_rows_reads_degrees_and_minutes():
    import pandas as pd

    from releasefinder.app import check_rows

    df = pd.DataFrame(
        {
            "Latitude": ["-0 00.52026", "0.01", "45 61"],
            "Longitude": ["77 22.55898", "77 21.6", "77 21.6"],
            "Distance (km)": [5.139, 5.0, 5.0],
        }
    )
    kept, problems = check_rows(df)
    assert list(kept["Latitude"]) == pytest.approx([-0.008671, 0.01])
    assert list(kept["Longitude"]) == pytest.approx([77.375983, 77.36])
    assert problems == [
        (2, "Latitude '45 61' has 61 minutes; minutes must be below 60")
    ]


def test_a_degree_minute_csv_keeps_its_text(monkeypatch):
    content = (TESTDATA / "example_equator_degmin.csv").read_bytes()
    kept, warnings, errors = read(monkeypatch, content, "degmin.csv")
    assert not warnings and not errors
    assert list(kept["Latitude"]) == ["-0 00.52026", "-0 00.69540", "0 01.22040"]


def test_long_problem_lists_are_cut_short():
    from releasefinder.app import SHOWN_PROBLEMS, describe_problems

    problems = [(i, "Latitude is empty") for i in range(SHOWN_PROBLEMS + 3)]
    lines = describe_problems(problems, lambda i: f"Row {i + 1}").splitlines()

    assert lines[0] == "- Row 1: Latitude is empty"
    assert len(lines) == SHOWN_PROBLEMS + 1
    assert lines[-1] == "- … and 3 more"


class Shown:
    """Stands in for st.warning and st.error, keeping what they would show."""

    def __init__(self):
        self.messages = []

    def __call__(self, message):
        self.messages.append(message)


def read(monkeypatch, content, name="survey.csv"):
    from releasefinder import app

    warnings, errors = Shown(), Shown()
    monkeypatch.setattr(app.st, "warning", warnings)
    monkeypatch.setattr(app.st, "error", errors)
    uploaded = io.BytesIO(content)
    uploaded.name = name
    return app.read_survey_csv(uploaded), warnings.messages, errors.messages


CRUISE_LOG = TESTDATA.parent / "docs" / "cruise-log"


def test_cruise_log_before_release_opens(monkeypatch):
    """The blank log, filled in with time and notes, opens without complaint."""
    header = (CRUISE_LOG / "ranges_before_release.csv").read_text()
    row = "2026-12-15 06:10:05,-0 00.5203,77.375983,5.139,first range\n"
    df, warnings, errors = read(monkeypatch, (header + row).encode())
    assert (len(df), warnings, errors) == (1, [], [])


def test_cruise_log_after_release_is_refused(monkeypatch):
    """Ranges to a moving mooring must not be taken for a survey."""
    header = (CRUISE_LOG / "recovery_log.csv").read_text()
    row = "2026-12-15 07:10:05,range,-0.008671,77.375983,5.139,,,\n"
    df, _, errors = read(monkeypatch, (header + row).encode())
    assert df is None
    assert "Missing: Distance (km)" in errors[0]


def test_skipped_csv_rows_are_reported_by_line_number(monkeypatch):
    kept, warnings, errors = read(monkeypatch, MESSY_CSV)

    assert len(kept) == 1
    assert not errors
    [warning] = warnings
    assert warning.startswith("4 of 5 rows in survey.csv were skipped")
    for line in (3, 5, 6, 7):  # the file's own line numbers
        assert f"- Line {line}:" in warning


def test_a_csv_without_usable_rows_is_an_error(monkeypatch):
    kept, _, errors = read(monkeypatch, b"Latitude,Longitude,Distance (km)\n95,0,1\n")
    assert kept is None
    assert errors == ["No usable rows in survey.csv."]


def test_a_csv_missing_a_column_names_it(monkeypatch):
    kept, _, errors = read(monkeypatch, b"Latitude,Longitude\n0,0\n")
    assert kept is None
    assert "Missing: Distance (km)." in errors[0]


def ring_fix(radius_ratios, depth_m=4744.0):
    """A fix from ships spread evenly round the release, at the given
    horizontal distances (as multiples of the depth)."""
    from test_solver import survey

    from releasefinder.solver import locate

    lats, lons, ranges = [], [], []
    for i, ratio in enumerate(radius_ratios):
        bearing = 360 * i / len(radius_ratios)
        lat, lon, rng = survey(
            0.0, 77.36, depth_m, ratio * depth_m, n=1, bearings_deg=[bearing]
        )[:3]
        lats += lat
        lons += lon
        ranges += rng
    return locate(lats, lons, ranges, depth_m), lats, lons


def test_a_close_survey_gets_advice_with_its_magnification():
    from releasefinder.app import radius_advice

    fix, lats, lons = ring_fix([0.4] * 4)
    advice = radius_advice(fix, lats, lons)
    assert "typically 0.4 times the depth" in advice
    assert "about 2.7 times as far" in advice  # sqrt(1 + 1/0.4²) = 2.69
    assert "about 1.2 times" in advice  # sqrt(1 + 1/1.5²) = 1.20


def test_a_wide_survey_gets_no_advice():
    from releasefinder.app import radius_advice

    assert radius_advice(*ring_fix([1.6] * 4)) is None


def test_one_range_from_overhead_does_not_set_off_the_advice():
    from releasefinder.app import radius_advice

    assert radius_advice(*ring_fix([0.05, 1.6, 1.6, 1.6, 1.6])) is None


def test_survey_pictures_are_shown_and_described(no_network):
    from releasefinder.app import IMAGES, SURVEY_IMAGES

    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception
    shown = [img.alt for image in at.get("image") for img in image.proto.imgs]
    assert shown == [alt for _, _, alt in SURVEY_IMAGES]
    android = TESTDATA.parent / "android/app/src/main/res/drawable-nodpi"
    for name, _, _ in SURVEY_IMAGES:
        # The Android app has its own copy of the same picture.
        assert (IMAGES / name).read_bytes() == (android / name).read_bytes()


def test_example_survey_is_advised_to_go_wider():
    at = run_example()
    [info] = at.info
    assert "typically 0.4 times the depth" in info.value


def alt_texts(at):
    """The screen-reader descriptions of the pictures, tables, map and 3-D view."""
    texts = [table.proto.alt for table in at.dataframe]  # incl. the editor
    texts += [img.alt for image in at.get("image") for img in image.proto.imgs]
    texts += [chart.proto.alt for chart in at.get("plotly_chart")]
    return texts


@pytest.mark.parametrize(
    ("view", "picture"),
    [("Map", "range circles of 3 ship positions"), ("3D view", "4744 m below")],
)
def test_every_display_is_described_for_screen_readers(view, picture):
    texts = alt_texts(run_example(view))

    # Two survey pictures, input table, results table, map or 3-D view.
    assert len(texts) == 5
    assert all(text.strip() for text in texts)
    assert any("largest misfit is 16.4 m" in text for text in texts)
    assert any(picture in text and "0.003617°N" in text for text in texts)
