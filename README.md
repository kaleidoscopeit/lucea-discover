# Lucea Discover

Lucea Discover is a self-hosted application for indexing existing folders and searching files from a browser. Your documents stay where they are. Lucea Discover keeps a separate index that you can explore and manage through its interface.

| Search | Indexed documents |
|:--:|:--:|
| ![Text search results in Lucea Discover](docs/images/ricerca.png) | ![Indexed documents and extracted text](docs/images/documenti.png) |

*Screenshots show the English interface with synthetic documents.*

## What it does today

- Indexes local folders mounted read-only, with manual scans and metadata-based updates.
- Searches names and text in PDFs and text files, with phrases, exclusions, prefixes and filters.
- Shows highlighted results, previews and indexed document details.
- Reports files that could not be processed, extraction limits and detected encodings.

The interface supports English, Italian, French, German and Spanish. Search is **text-based**. Semantic search, OCR, remote agents and per-user document permissions are not yet available.

## Get started

Install Docker and Docker Compose. Create a `.env` file in the project directory with an **absolute path to an existing folder**:

```dotenv
LUCEA_ARCHIVE_HOST=/absolute/path/to/documents
```

```sh
docker compose up --build -d
```

Open **http://127.0.0.1:8088**, create the administrator and add a source. The container needs read access to the archive. For networking, permissions and data management, see the [installation guide](docs/installation.md).

The administrator can select any folder readable within the mounted archive. Lucea Discover does not enforce per-user file permissions, so mount only documents that everyone authorized to use the application may search.

Lucea Discover is an **experimental prototype**. Use it in a trusted environment and do not expose it directly to the Internet. Read the [security notes](docs/security.md) before opening it to other users.

## Documentation

[Installation](docs/installation.md) · [Usage and search](docs/usage.md) · [Architecture](docs/architecture.md) · [Security and data](docs/security.md) · [Contributing and reports](docs/contributing.md)

## License

Lucea Discover is distributed under the [GNU Affero General Public License, version 3 only](LICENSE) (`AGPL-3.0-only`). See the [third-party notices](THIRD_PARTY_NOTICES.md) for its dependencies, including PyMuPDF/MuPDF, chardet and Vue.
