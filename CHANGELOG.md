# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- **The Docker image runs as an unprivileged user** (`app`, uid 10001). A `/data` volume created by an older image
  must be handed to that user once (since the compose files set `cap_drop: [ALL]`, re-add `CHOWN` and
  `DAC_OVERRIDE` or use `docker run` directly):
  `docker compose run --rm --user root --cap-add CHOWN --cap-add DAC_OVERRIDE gracenote2xmltv chown -R app:app /data`
  (see `README.md` Troubleshooting for Compose v1 and Podman).
- Base images in the Dockerfile are pinned by digest (`python:3.15-slim`, `ghcr.io/astral-sh/uv:0.14.0`).
- **New release channels.** Every merge to `main` publishes `ghcr.io/andyg-0/tvtv2xmltv:edge` and `:sha-<commit>`
  (linux/amd64). Other image tags move only through the "Promote" workflow, which also writes the GitHub release
  notes: `:test` and `:vX.Y.Z-rc.N` when `edge` is promoted to `test`; `:stable`, `:vX.Y.Z` and `:latest` when `test`
  is promoted to `stable`. The root `release.sh` and `docker.yml` workflow are gone.

### Added
- `CLAUDE.md`, `ARCHITECTURE.md`, Dependabot config, release-notes config (`.github/release.yml`).
- `.preview/` contract with a Playwright smoke suite, also run on every PR (`.github/workflows/e2e.yml`).

## [4.0.0] - 2026-12-23

### Changed
- **Python 3.14 or newer is now required.** Python 3.9 through 3.13 are no longer
  supported; CI tests 3.14 and 3.15, and the Docker image uses 3.15.

### Fixed
- Feed statistics no longer count a program's unparseable start time as a day of
  guide data or show it in the date range.

### Documentation
- Documented `GRACENOTE_STREAM_BASE_URL` and `GRACENOTE_EXTERNAL_URL`, corrected the
  `GRACENOTE_DEFAULT_LINEUP` default, and added the missing `uv venv` install step.

## [3.1.0] - 2026-08-22

### Added
- `GRACENOTE_*` environment variables, now preferred. The `TVTV_*` names still work as aliases.
- Web dashboard at `/list` and `/dashboard` with a button to reload the feeds
- Date range, file size and last-refreshed time in the feed statistics

### Changed
- The default timezone is now `America/Phoenix` (was `America/New_York`) and the default
  lineup is `85142_OTA` (was `30236_OTA`)
- The Docker Compose service, container and image are now named `gracenote2xmltv`

## [3.0.0] - 2026-08-21

Includes everything since 1.0.0; version 2.0.0 was never published.

### Added
- Support for multiple lineup configurations via `TVTV_LINEUPS` (comma-separated list)
- Each lineup now generates its own separate XMLTV file
- Lineup-specific endpoints: `/<lineup-id>.xml` for accessing individual lineup files
- HTML index page listing all available lineups when multiple lineups are configured
- Optional channel stream URLs for HDHomeRun via `TVTV_STREAM_BASE_URL`
- Mock mode (`TVTV_MOCK_MODE=true`) for testing without hitting the real API
- Mock fixture data for the `85142_OTA` and `85142_AZ02490` lineups
- `run_server_mock.sh` script for easy mock mode testing

### Changed
- **Replaced the tvtv.us backend with Gracenote's free consumer grid API**
  (`tvlistings.gracenote.com`, the same backend behind Zap2it.com/TVGuide.com),
  since tvtv.us discontinued its public API (`/api/v1/...` routes now 404;
  the site's current guide is served through a session-bound internal API that
  isn't practical to replicate).
- Lineup IDs now use the format `{zipCode}_{headendId}` (e.g. `85142_OTA` for
  local broadcast, `85142_AZ02490` for a specific cable/satellite provider)
  instead of tvtv.us's opaque lineup IDs.
- Raised `TVTV_DAYS` max from 8 to 14, matching Gracenote's available guide
  window (previously capped by tvtv.us).
- `convert()` method now returns a dictionary mapping lineup IDs to XMLTV data
- `save_to_file()` method now returns a list of saved file paths
- Server mode automatically creates and serves separate files for each lineup
- Health endpoint now includes `lineups` array and `files_exist` boolean
- **Implemented conservative rate limiting to prevent 429 errors:**
  - Delay after each request: **750ms** (1.5x the proven iptv-org value of 500ms)
  - Delay between grid batches: **1.5 seconds**
  - Delay between lineups: **3 seconds**
  - 429 error exponential backoff: **5s → 10s → 20s**

### Deprecated
- `TVTV_LINEUP_ID` is now deprecated in favor of `TVTV_LINEUPS` (still supported for backward compatibility)

## 1.0.0 - 2025-12-28

### Added
- Initial release of tvtv2xmltv
- Python-based converter from tvtv.us to XMLTV format
- HTTP server to serve XMLTV files
- Automatic periodic updates of guide data
- Docker support with Dockerfile and docker-compose.yml
- Comprehensive test suite with pytest
- Configuration via environment variables
- Health check endpoints
- GitHub Actions CI/CD workflows
- Support for multiple timezones
- Batch processing to avoid API rate limits
- Retry logic for failed requests
- Full XMLTV format support including:
  - Channel information (number, call sign, logo)
  - Program details (title, subtitle)
  - Program metadata (categories, HD/stereo flags, new episodes)
  - Accurate start/stop times

### Documentation
- Comprehensive README with usage instructions
- Docker deployment guide
- Integration guides for Jellyfin, Plex, and Emby
- Contributing guidelines
- Example environment configuration

### Testing
- Unit tests for all major components
- Integration tests
- Comprehensive code coverage
- Continuous integration with GitHub Actions

[Unreleased]: https://github.com/AndyG-0/tvtv2xmltv/compare/v4.0.0...HEAD
[4.0.0]: https://github.com/AndyG-0/tvtv2xmltv/compare/v3.1.0...v4.0.0
[3.1.0]: https://github.com/AndyG-0/tvtv2xmltv/compare/v3.0.0...v3.1.0
[3.0.0]: https://github.com/AndyG-0/tvtv2xmltv/releases/tag/v3.0.0
