# Contributing and reports

Lucea Discover is a personal open-source project. Bug reports, documentation improvements, translations and code contributions are welcome.

## Reporting a problem

Open an issue in the project repository. Describe what you expected, what happened, and the steps needed to reproduce it. Include the relevant component version or build revision, operating system and installation method.

Use synthetic files when possible. Remove document contents, private paths, search terms, credentials and other sensitive information from reports, screenshots and logs.

## Contributing changes

For a substantial change, open an issue first to discuss the approach. For a smaller fix, a pull request with a short explanation is welcome. Keep changes focused and describe how you checked them.

The [installation guide](installation.md) explains how to build and run the project with Docker Compose. Use a test archive and a separate data volume when trying changes. The Vue frontend can also be checked from the `frontend` directory with `npm ci` followed by `npm run build`.

The automated Python test suite is not included in the repository yet. Describe the manual checks you performed and use synthetic documents for examples.

Contributions to Lucea Discover are provided under the project's [GNU Affero General Public License version 3 only](../LICENSE) (`AGPL-3.0-only`). Dependencies retain their own licenses.

## Security issues

Please avoid posting vulnerability details or sensitive documents in a public issue. If private vulnerability reporting is enabled for the repository, use the **Report a vulnerability** option under its Security tab. Otherwise contact the maintainer through an available private channel before sharing technical details.
