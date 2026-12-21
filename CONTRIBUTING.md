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

Container image builds and releases are automated via GitHub Actions (`.github/workflows/docker.yml`).

Maintainers can release new versions using `release.sh`, which runs pre-release quality checks, synchronizes versions across project files, creates an annotated Git tag (`vX.Y.Z`), and pushes to GitHub to trigger the Actions build and publishing pipeline:

```bash
# Dry run preview
./release.sh --dry-run

# Release patch / minor / major bump
./release.sh --patch
./release.sh --minor
./release.sh --major

# Release explicit version and watch GitHub Actions workflow live
./release.sh 2.1.0 --watch
```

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
