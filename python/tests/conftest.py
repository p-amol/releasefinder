import json
from pathlib import Path

import pytest

TESTDATA = Path(__file__).resolve().parents[2] / "testdata"


def load_cases():
    return [json.loads(p.read_text()) for p in sorted(TESTDATA.glob("*.json"))]


CASES = load_cases()


@pytest.fixture(params=CASES, ids=lambda c: c["name"])
def case(request):
    """Every shared case in testdata/."""
    return request.param


@pytest.fixture(params=[c for c in CASES if "prototype" in c], ids=lambda c: c["name"])
def prototype_case(request):
    """The shared cases that record a result for the old prototype solver."""
    return request.param


@pytest.fixture(params=[c for c in CASES if "truth" in c], ids=lambda c: c["name"])
def synthetic_case(request):
    """The synthetic shared cases, whose true release position is known."""
    return request.param
