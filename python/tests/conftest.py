import json
from pathlib import Path

import pytest

TESTDATA = Path(__file__).resolve().parents[2] / "testdata"


def load_cases():
    return [json.loads(p.read_text()) for p in sorted(TESTDATA.glob("*.json"))]


@pytest.fixture(params=load_cases(), ids=lambda c: c["name"])
def case(request):
    return request.param
