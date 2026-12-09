"""
Run the app the way a real Streamlit server does: in a fresh Python process,
with the script on Streamlit's own thread, calculating more than once.

pyarrow 25.0.0 crashes the whole process (a segmentation fault) the second
time the app runs after a calculation, but only when pyarrow is first used
on Streamlit's script thread. Inside pytest the crash does not happen, so the
in-process tests in test_app.py all passed while the real app crashed. A
crash here takes down only the child process, and the test reports it.
"""

import subprocess
import sys
from pathlib import Path

import pytest

import releasefinder

pytest.importorskip("streamlit.testing.v1")

APP = Path(releasefinder.__file__).with_name("app.py")

RERUNS = f"""
from streamlit.testing.v1 import AppTest

for view in ["Map", "3D view", "Map"]:
    at = AppTest.from_file({str(APP)!r}, default_timeout=120).run()
    at.sidebar.radio[0].set_value(view).run()
    at.sidebar.button[0].click().run()
    assert not at.exception, at.exception
print("done")
"""


def test_app_survives_repeated_calculations_in_a_fresh_process():
    result = subprocess.run(
        [sys.executable, "-c", RERUNS],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    # A negative return code means the process was killed by a signal:
    # -11 is a segmentation fault.
    assert result.returncode == 0, (
        f"the app's process ended with code {result.returncode}\n"
        f"{result.stderr[-2000:]}"
    )
    assert "done" in result.stdout
