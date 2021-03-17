# deng-base
Base libraries for data engineering

## Getting Started
### Installation

If you're not a developer, install dependencies without dev dependencies with:
```bash
poetry install --no-dev
```

If you are a developer, you can install including dev dependencies with:
```bash
poetry install
```

To set up pre-commit hooks (for checking type hints, formatting, linting, tests):
```bash
make init
```
This will install development dependencies (if you haven't already done so),
as well as set up `git` pre-commit hooks using `pre-commit` (https://pre-commit.com/).
