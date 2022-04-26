# deng-base
Base libraries for data engineering

## Getting Started
### Installation

The `pytest-snowflake` package is installed from Sonder's internal Artifactory PyPI repository.
You will need to set two environment variables for this to work:

POETRY_HTTP_BASIC_SONDER_USERNAME=<username>
POETRY_HTTP_BASIC_SONDER_PASSWORD=<password>

The values for these variables are stored in LastPass.
Look for "Artifactory PyPI Repository" in the "Data Engineering" folder.

You can find instructions to access to LastPass here: https://sonder.help/en/Engineering/DEng/GettingStarted/Accounts

Alternatively the credentials can be found in AWS Secrets Manager.
* Account: sonder-prod-data (078794231609)
* Secret name: `Artifactory/PyPI/credentials`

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
https://sonder.jfrog.io/artifactory/sonder-python/deng-base/

Note: The build will fail to push the package to the internal PyPI repository
if a package with the same version number already exists.
