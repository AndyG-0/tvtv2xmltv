# CLAUDE.md

How to work in this repo. tvtv2xmltv fetches TV listings from Gracenote's free grid API, converts them to XMLTV,
and serves the files over HTTP (Flask). How the parts fit together is in [ARCHITECTURE.md](ARCHITECTURE.md); user
docs and every setting are in [README.md](README.md).

## Install, run, test

Python 3.14 or newer (`requires-python = ">=3.14"`). Use `uv`.

```bash
uv venv --python 3.14
uv pip install -e '.[dev]'

# The checks CI runs (.github/workflows/ci.yml and edge.yml), in this order:
.venv/bin/flake8 src/ tests/ --count --select=E9,F63,F7,F82 --show-source --statistics
.venv/bin/black --check src/ tests/
.venv/bin/pytest tests/ -q -o pythonpath=src

# Run the server against fixture data, no network (port 8081, two lineups):
./run_server_mock.sh
# Run against the real API with settings from .env (copy .env.example):
./run_server.sh
# One-off conversion:
uv run python src/main.py --mode convert --output guide.xml
```

`./run_ci.sh` runs the same lint, format and test steps plus bandit/safety locally (`--fix` formats first).

## Layout

- `src/main.py`: CLI entry point (`--mode serve|convert`).
- `src/tvtv2xmltv/`: the package. `config.py` (env vars), `gracenote_client.py` (HTTP client for the grid API),
  `mock_client.py` (same interface, reads `tests/fixtures/`), `converter.py` (fetch, convert, write files, stats),
  `xmltv_generator.py` (XMLTV strings), `server.py` (Flask routes, dashboard HTML, background refresh).
- `tests/`: pytest, one `test_<module>.py` per module. `tests/fixtures/` holds recorded API responses; the mock
  client and the Docker image use them too, so don't move or rename them.
- `.preview/`: the claude-queue preview contract (`preview.toml`, `compose.yaml`) and the Playwright smoke suite in
  `.preview/e2e/`.
- `.github/workflows/`: `ci.yml` (lint, tests on 3.14 and 3.15, bandit), `e2e.yml` (preview suite on PRs),
  `edge.yml` (push to main: tests, image `:edge` + `:sha-<12>`, git tag `edge`), `promote.yml` (manual promotion).
- `scripts/release.sh`: promotion to `test`/`stable`, copied from the claude-queue template. Don't edit it here.

## Conventions

- Black, line length 100; flake8. CI only fails flake8 on syntax errors and undefined names (`E9,F63,F7,F82`).
- Settings come from environment variables only, read once in `Config`. Every setting has a `GRACENOTE_*` name and
  a legacy `TVTV_*` alias (`_get_env`); add both for a new one, and document it in README's table and
  `.env.example`. Invalid numbers fall back to the default instead of raising.
- Errors: the API client retries and raises; `converter` raises `ValueError` for empty data; the server's
  `_update_xmltv` catches everything and logs with `print`, so a failed refresh keeps the last good files.
  Logging is `print` throughout (the container runs with `PYTHONUNBUFFERED=1`).
- Times are timezone-aware (`datetime.now(timezone.utc)`, `pytz` for the guide timezone).
- Tests: plain pytest functions and fixtures. Config tests set `os.environ` and clear it with `_clear_env()`;
  client tests mock HTTP with `responses`; server tests use Flask's `test_client()` and `monkeypatch` the converter.
  Never call the real API in a test. A bug fix comes with a test that fails without it.
- The dashboard is one f-string in `server.py` (CSS braces doubled `{{ }}`). A UI change updates
  `.preview/e2e/tests/` in the same PR.

## Gotchas

- Multi-lineup mode writes `<lineup>.xml` to the **current directory** (`/app` in the image), not next to
  `GRACENOTE_OUTPUT_FILE`; only single-lineup mode uses that path. The image's user owns `/app` for this reason.
- The runtime default lineup (`/set-default/<id>`) is saved as `.gracenote_default_lineup` next to
  `GRACENOTE_OUTPUT_FILE` (`/data` in the image). `GRACENOTE_DEFAULT_LINEUP` always wins over it.
- `convert()` sleeps 3 s between lineups (rate limiting), so a manual `/update` with several lineups is slow.
- `GRACENOTE_DAYS` is clamped to 1..14.
- The image runs as user `app` (uid 10001). A `/data` volume created by an older, root-run image must be
  `chown`ed once (README, Troubleshooting).
- The version in `pyproject.toml`/`__init__.py` is not bumped by releases: release versions are git tags made by
  `scripts/release.sh`.
- In the Dockerfile the base images are pinned by digest; let Dependabot move them.

## Releases

Every merge to `main` is the `edge` channel. Promote with the Actions tab's "Promote" workflow (or
`gh workflow run promote.yml -f channel=test`, then `-f channel=stable`). The version bump comes from PR labels:
`breaking` major, `feature`/`enhancement` minor, anything else patch; `.github/release.yml` sorts the notes.
