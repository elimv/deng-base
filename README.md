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


## Publishing the Package
Create a tag locally and push the tag to github. The tag's pattern should be `cli-v<major>.<minor>.<patch>` where "<major>.<minor>.<patch>"
follow semantic versioning (see https://semver.org/). 

```bash
git tag cli-v0.2.0
git push origin cli-v0.2.0
```

Pushing the tag to github will initiate a CI build. 
If successful the CI build will publish the package to our internal PyPI repository:
https://nexus.infra.sndr.to/#browse/browse:sonder-python:deng-base

Note: The build will fail to push the package to the internal PyPI repository
if a package with the same version number already exists.