"""Run the Streamlit app headlessly on its built-in example data."""

import io
from pathlib import Path

import pytest

import releasefinder

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

APP = Path(releasefinder.__file__).with_name("app.py")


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


def test_fitting_depth_needs_four_rows():
    at = streamlit_testing.AppTest.from_file(str(APP), default_timeout=120).run()
    fit_depth = next(
        c for c in at.sidebar.checkbox if c.label.startswith("Fit the depth")
    )
    fit_depth.check().run()
    assert any("At least 4 complete rows" in w.value for w in at.warning)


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
        (4, "Latitude 'north' is not a number"),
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
        (1, "Longitude '-inf' is not a number"),
    ]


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


def test_example_survey_is_advised_to_go_wider():
    at = run_example()
    [info] = at.info
    assert "typically 0.4 times the depth" in info.value


def alt_texts(at):
    """The screen-reader descriptions of the tables, map and 3-D view."""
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

    assert len(texts) == 3  # input table, results table, map or 3-D view
    assert all(text.strip() for text in texts)
    assert any("largest misfit is 16.4 m" in text for text in texts)
    assert any(picture in text and "0.003617°N" in text for text in texts)
