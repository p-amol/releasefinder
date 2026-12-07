# Changelog

All notable changes to `releasefinder` are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and version numbers follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Python package `releasefinder` with the Streamlit app, imported from the
  earlier `trilateration/streamlit` prototype.
- Shared test case `testdata/example_equator.json` (from the original
  `lonlat.dat` survey) and a pytest suite that checks against it.
- CI workflow for lint and tests.
