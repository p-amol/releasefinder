"""Command-line entry point: launches the Streamlit app."""

import sys
from pathlib import Path

# Streamlit sends usage statistics from the browser unless told not to. The
# app promises to send nothing, so turn them off. Options the user gives on
# the command line come later, so they still take precedence.
NO_USAGE_STATS = "--browser.gatherUsageStats=false"


def main():
    from streamlit.web import cli as stcli

    app = Path(__file__).with_name("app.py")
    sys.argv = ["streamlit", "run", str(app), NO_USAGE_STATS, *sys.argv[1:]]
    sys.exit(stcli.main())


if __name__ == "__main__":
    main()
