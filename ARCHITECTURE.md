# Architecture

tvtv2xmltv is a single-process Python service: it pulls TV listings from Gracenote's free grid API, turns them into
XMLTV files on disk, and serves those files and a small dashboard over HTTP. There is no database. How to build
and test it is in [CLAUDE.md](CLAUDE.md); settings are in [README.md](README.md).

## Components

```
src/main.py ──> Config (config.py)
   │
   ├─ --mode convert ──> TVTVConverter.save_to_file() ──> exit
   │
   └─ --mode serve ──> XMLTVServer (server.py, Flask)
                          │  routes: /, /xmltv.xml, /<lineup>.xml, /list, /dashboard,
                          │          /set-default/<lineup>, /health, /stats, /update
                          │  background thread: _update_loop every UPDATE_INTERVAL
                          ▼
                       TVTVConverter (converter.py)
                          │  per lineup: client.get_lineup_channels(), get_grid_data() per day
                          ├─> GracenoteClient (gracenote_client.py)  real API, retries, rate-limit waits
                          ├─> MockTVTVClient (mock_client.py)        tests/fixtures/*.json when MOCK_MODE
                          └─> XMLTVGenerator (xmltv_generator.py)    builds the XMLTV document as a string
```

- **`Config`** reads every setting from environment variables once, at start-up (`GRACENOTE_*`, with `TVTV_*`
  aliases). Nothing else reads the environment.
- **`GracenoteClient`** is the only code that talks to the network. It turns a lineup ID (`<zip>_<headend>`) into
  the grid API's parameters, fetches the grid in time windows, and maps events to the dict shape the generator
  expects. `MockTVTVClient` has the same two methods and returns the fixtures instead.
- **`TVTVConverter`** picks a client per lineup (mock or real), fetches channels and `days` of grid data, asks the
  generator for XMLTV, writes the files, and keeps per-lineup statistics in memory (`converter.stats`).
- **`XMLTVGenerator`** is pure: data in, XMLTV string out, times converted to the configured timezone.
- **`XMLTVServer`** owns the Flask app, the refresh thread, and the lock that keeps refreshes one at a time. The
  dashboard HTML is rendered inline in `server.py`.

## Where state lives

- **XMLTV files** on disk: single-lineup mode writes `GRACENOTE_OUTPUT_FILE` (`/data/xmltv.xml` in the image);
  multi-lineup mode writes `<lineup>.xml` in the current working directory (`/app` in the image). The server maps
  lineup to file in `lineup_files`, filled after the first refresh.
- **Runtime default lineup**: `.gracenote_default_lineup` next to `GRACENOTE_OUTPUT_FILE` (legacy
  `.tvtv_default_lineup` is still read). `GRACENOTE_DEFAULT_LINEUP` overrides it.
- **Statistics and last update time**: in memory only, rebuilt on every refresh; lost on restart.

## Boundaries

- Only `gracenote_client.py` makes HTTP requests; only `config.py` reads environment variables.
- `xmltv_generator.py` does no I/O. File writes happen in `converter.save_to_file()` (and the server's default-lineup
  file).
- Routes serve files that a refresh has already written; a request never fetches from the API, except `/update`,
  which runs a refresh in the request (under the same lock as the background thread).
- Tests never reach the real API: HTTP is mocked with `responses`, and the server tests replace the converter.

## Why it is built this way

- **Refresh before serving.** `run()` does a full refresh before Flask starts, so the first request (and the
  container health check) waits for that refresh. If it fails, Flask still starts and the feeds answer 503 until a
  later refresh works (see Known issues).
- **A failed refresh keeps the old files.** `_update_xmltv` catches every exception and logs it, so an API outage
  leaves the last good guide in place instead of an empty one.
- **XMLTV as strings, not an XML library.** The generator builds lines with `xml.sax.saxutils.escape`; the format
  is small and fixed, and this keeps the output byte-for-byte predictable.
- **Mock mode ships in the image.** The fixtures are copied into the image so the same image can run with no
  network: the claude-queue preview and edge copies use it (`.preview/compose.yaml`).
- **`TVTV_*` aliases** keep old deployments working after the move from tvtv.us to the Gracenote API.

## Delivery

- Every push to `main` runs `.github/workflows/edge.yml`: unit tests, then the image
  `ghcr.io/andyg-0/tvtv2xmltv:edge` and `:sha-<12 hex>`, then the git tag `edge`. Each architecture (linux/amd64, linux/arm64) is built on its
  own native runner and pushed as `:sha-<12 hex>-<arch>`; a last step joins them into the multi-arch tags, which
  promotion retags as they are.
- `.github/workflows/promote.yml` runs `scripts/release.sh` to promote `edge` to `test` (`vX.Y.Z-rc.N`) and `test`
  to `stable` (`vX.Y.Z`, also `:latest`) by retagging the same image, with release notes grouped by
  `.github/release.yml`.
- PRs run `ci.yml` and `e2e.yml` (the preview's Playwright suite against the image in mock mode).

## Known issues

- Multi-lineup files land in the working directory, not next to `GRACENOTE_OUTPUT_FILE`, so in Docker they are not
  on the `/data` volume and are rebuilt on every start.
- `/health` always answers 200 once Flask is up, even when the last refresh failed (`files_exist` and
  `last_update` say more).
- The server uses Flask's built-in development server.
- `/update` accepts GET and has no authentication, so anyone who can reach the port can trigger API fetches.
- The dashboard HTML, CSS and JS live in one large f-string in `server.py`.
- `pyproject.toml`'s version is not tied to the release tags.
- On PRs only the amd64 image runs the e2e suite (`e2e.yml`); the arm64 image is only built and import-checked
  before it is published.
