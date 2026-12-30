# Contributing to tvtv2xmltv

Thank you for your interest in contributing to tvtv2xmltv! This document provides guidelines and instructions for contributing.

## Development Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/AndyG-0/tvtv2xmltv.git
   cd tvtv2xmltv
   ```

2. **Install uv (if not already installed)**
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

3. **Install dependencies and pre-commit hooks**
   ```bash
   uv venv
   uv pip install -e ".[dev]"
   uv run pre-commit install
   # or run: ./run_ci.sh --install-hooks
   ```

4. **Run tests**
   ```bash
   PYTHONPATH=src uv run pytest tests/ -v
   ```

## Code Style

We use the following tools to maintain code quality:

- **Black** for code formatting (max line length: 100)
- **Flake8** for linting
- **Pre-commit** for automated commit hooks
- **Pytest** for testing

Before submitting a PR, run the local CI script which mirrors GitHub Actions:

```bash
# Run all local CI checks (linting, tests with coverage, security scans)
./run_ci.sh

# Or auto-format and run checks
./run_ci.sh --fix
```

You can also run specific checks individually:

```bash
# Format code
uv run black src/ tests/

# Lint code
uv run flake8 src/ tests/ --max-line-length=100

# Run pre-commit checks on all files
uv run pre-commit run --all-files

# Run tests with coverage
PYTHONPATH=src uv run pytest tests/ --cov=tvtv2xmltv --cov-report=term
```

## Testing

- Write tests for all new features
- Ensure all tests pass before submitting a PR
- Maintain or improve code coverage
- Tests are located in the `tests/` directory

## Pull Request Process

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Write or update tests as needed
5. Ensure all tests pass
6. Run linting and formatting tools
7. Commit your changes (`git commit -m 'Add amazing feature'`)
8. Push to the branch (`git push origin feature/amazing-feature`)
9. Open a Pull Request

## Pull Request Guidelines

- Provide a clear description of the changes
- Reference any related issues
- Include test coverage for new features
- Update documentation as needed
- Follow the existing code style
- Keep changes focused and atomic

## Release Process

Every merge to `main` is released to the `edge` channel by `.github/workflows/edge.yml` (unit tests, then the image
`ghcr.io/andyg-0/tvtv2xmltv:edge` and `:sha-<commit>`, then the git tag `edge`). Maintainers promote it with the
"Promote" workflow (`.github/workflows/promote.yml`, which runs `scripts/release.sh`): `edge` to `test`, then
`test` to `stable`. Promotion retags the edge image, never rebuilds it. See "Releasing" in the README.

Label every PR so the version bump and release notes come out right: `breaking` (major), `feature` or
`enhancement` (minor), `bug`/`fix`/`security`, `dependencies`, `standards`/`maintenance`/`ci`/`docs` (patch).
`skip-changelog` leaves a PR out of the notes.

## Preview copies

`.preview/` is the contract the claude-queue runner uses to start a PR as a throwaway preview: `preview.toml` says
which service to link and how to check its health, and `compose.yaml` runs the app image in mock mode with the
two fixture lineups (no network, no secrets). `.preview/e2e/` is a Playwright smoke suite (dashboard, feeds,
Reload). It runs after each preview starts and, through `.github/workflows/e2e.yml`, on every PR.

To run the suite yourself (Docker with Compose v2):

```bash
export PREVIEW_ID=local PREVIEW_PROFILE=demo PREVIEW_URL_APP=http://app:8080
docker compose -f .preview/compose.yaml --profile e2e build
docker compose -f .preview/compose.yaml up -d --wait app
docker compose -f .preview/compose.yaml run --rm --no-deps e2e
docker compose -f .preview/compose.yaml down --volumes
```

A change to the dashboard or the fixtures updates `.preview/e2e/tests/` in the same PR. The tests run on data that
persists between deploys, so they must not change what `/` serves (no "Set as default"). Keep `@playwright/test`
and the `mcr.microsoft.com/playwright` image on the same version (1.63.0).

## Reporting Bugs

If you find a bug, please open an issue with:

- A clear description of the bug
- Steps to reproduce
- Expected behavior
- Actual behavior
- Environment details (OS, Python version, etc.)

## Feature Requests

We welcome feature requests! Please open an issue with:

- A clear description of the feature
- Use cases and benefits
- Any implementation ideas you have

## Code of Conduct

- Be respectful and inclusive
- Provide constructive feedback
- Focus on what's best for the project
- Show empathy towards other contributors

## Questions?

If you have questions, please:

- Check the README.md first
- Search existing issues
- Open a new issue if your question isn't answered

Thank you for contributing! 🎉
