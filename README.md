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
We use bubble-wrap (https://github.com/Flatbook/bubble-wrap) to publish the official and beta 
version of this repo. To publish beta version, create a tag locally and push the tag to the 
github. The tag should have the pattern `<major>.<minor>.<patch>b<number>`. For example,  
do the following to tag and publish the current commit as version `0.5.1b0`:

```bash
git tag 0.5.1b0
git push origin 0.5.1b0
```

To publish the official package, update the "version" in the pyproject.toml file for this repo. 
Make sure the version number doesn't already exist in the private package repo. If deng-base package
with the same version number already exists, it won't re-publish this version again. Note 
also bubble-wrap does not permit skipping a version (e.g. 0.5.0 -> 2.0.0, or 0.5.0 -> 0.7.0). 
Details of bubble-wrap can be found here: https://sonder.help/en/Engineering/Data/HowToGuides/PublishingPythonPackagesWithCircleCI

If successful the CI build will publish the package to our internal PyPI repository:
https://sonder.jfrog.io/artifactory/sonder-python/deng-base/


## SonderSnowflake

The `SonderSnowflake` class is a wrapper around the `snowflake-connector-python` package.
It provides a few convenience methods for executing queries and loading data to/from Snowflake.

When creating a `SonderSnowflake` object you can specify a query tag to be used for all queries.
This is done with the `query_tag` argument. If this argument is not provided, the query tag will
default to the value of the `DENGBASE__SNOWFLAKE_QUERY_TAG` environment variable, if it is set.

## Dependency Management
This project uses `Dependabot` to manage dependencies and keep them up-to-date. 
`Dependabot` is configured to check for updates daily and will first try to resolve dependencies
using the public `PyPI` registry then it will check the private `AWS CodeArtifact` registry.

To access the private registry, Dependabot authenticates using a token stored in the `CODE_ARTIFACT_TOKEN` GitHub secret.
This token is automatically refreshed, ensuring uninterrupted access to the private registry. [Here is the repo for dependabot-secret-updater](https://github.com/Flatbook/dependabot-secret-updater)

The `Dependabot` configuration is defined in the `.github/dependabot.yml` file. 

For more details about `Dependabot`, check the [official documentation](https://docs.github.com/en/code-security/dependabot/dependabot-version-updates/configuration-options-for-the-dependabot.yml-file#assignees).