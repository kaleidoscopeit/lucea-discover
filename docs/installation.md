# Installation and maintenance

Lucea Discover is built locally with Docker Compose. One container includes the interface and the local engine. The frontend build uses Node.js in a build container. Neither the final image nor the host requires Node.js. You need Docker, Docker Compose, and access to the registries that provide the build dependencies.

## Start Lucea Discover

In the project directory, create a `.env` file containing the absolute path to the directory you want to make available to Lucea Discover:

```dotenv
LUCEA_ARCHIVE_HOST=/absolute/path/to/documents
LUCEA_HOST_BIND=127.0.0.1
LUCEA_HOST_PORT=8088
```

Replace the path with an existing directory, then run:

```sh
docker compose up --build -d
docker compose logs -f
```

Open `http://127.0.0.1:8088` on the server. Create the administrator account on first access, before allowing other people to connect. Lucea Discover can index folders within the mounted archive, including the archive root.

The host directory is mounted at `/archive` as **read-only**. The container runs with UID/GID `65534` and needs permission to traverse directories and read documents on the host filesystem. Indexes and settings are stored in the Compose project's `lucea_data` Docker volume, separately from the original archive.

Before scanning, check that the intended archive is mounted and accessible. A scan that finds a previously indexed branch completely empty awaits approval while preserving the published index. The prepared scan is stored in the data volume under `/data/scans` until approval or replacement. It contains extracted text and requires protection and disk space. This safeguard cannot detect every missing mount or missing subfolder. See [Sources and scans](usage.md#sources-and-scans).

## Network access

By default, the port is bound only to `127.0.0.1`. You can use an external reverse proxy or change `LUCEA_HOST_BIND` to a host address reachable on your trusted network. A proxy in another container must be able to reach the published host address and port. Lucea Discover does not need to join a proxy-specific Docker network.

Lucea Discover does not terminate TLS itself. Public access and installations shared by different users require additional measures and review. See [Security and data](security.md).

## Updates and data

After updating the local source, run this from the project directory:

```sh
docker compose up --build -d
```

The data volume is separate from the image. Back up the database and original documents before updating. For a consistent SQLite backup, use its backup API or stop Lucea Discover before copying the volume contents. The index contains extracted text and settings, so protect it as you would the original documents.

`docker compose down` removes the project's containers but preserves named volumes. Adding `-v` also deletes the project's volumes and therefore **the database, users, settings and indexes**. Use it only when you intend to delete that data. It does not delete the read-only host archive.

Lucea Discover runs on Linux. PDF worker memory monitoring uses `/proc`. Binary dependencies have not yet been verified on every architecture.

## Worker diagnostics

The local agent page can temporarily enable detailed worker error logs for 30 minutes. The setting is sent through the authenticated API and takes effect without a restart.

Activation lasts 30 minutes, including across container restarts. The agent page shows the current status and its expiration time. Detailed error logs can contain document names and paths. They remain in the configured container logs after diagnostics is disabled, so restrict access and handle them accordingly. Diagnostics covers worker exceptions and does not enable additional output from the isolated PDF parser.

## Automated GitHub builds

The `.github/workflows/container.yml` workflow builds the image on every branch or tag push and on pull requests. A branch push, including one to the default branch, does not log in to the registry or publish an image. Pushing a Git tag beginning with `v`, such as `v0.1.0`, publishes the corresponding image tag and a commit-specific tag to GitHub Container Registry. It does not update `latest`.

To recommend a published version as `latest`, open the Container workflow in GitHub Actions, choose **Run workflow**, select that version's Git tag as the ref and enable **Publish the selected version tag as latest**. This rebuilds and publishes the selected version along with `latest`. A manual run without the option only builds. The option only publishes when the selected ref is a tag beginning with `v`.

Publishing uses the workflow's `GITHUB_TOKEN` and requires GitHub Actions to have permission to write repository packages. Package visibility is managed in GitHub settings.

Published builds include SBOM and provenance attestations. The frontend automatically generates bundled library notices at `/app/static/.vite/license.md`. Python and Debian packages retain their license files in the image. The automated inventory helps with review but does not by itself guarantee complete attribution or license compliance.
