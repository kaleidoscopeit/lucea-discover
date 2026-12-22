# Current architecture

Lucea Discover runs in a single container. The Vue/TypeScript GUI is compiled into static assets, and the Python server provides the GUI and API. A local worker in the same container manages the scan and cleanup queues. No external search service or separate database is required.

```text
Browser → GUI and API → Lucea Engine → SQLite /data/core.sqlite
                              │
                              ├─ scan /archive (read-only)
                              └─ isolated PDF process → PyMuPDF / MuPDF
```

SQLite stores users, source settings, jobs, the document catalog and the FTS5 text index. The index contains extracted text, so treat the data volume as sensitive. During a scan, updates are prepared separately and published in a transaction. The previous index remains available until publication.

Prepared scans that require approval remain in `/data/scans/<job-id>`, with their state recorded in the main database. The local worker can publish an approved scan without extracting its files again. A new scan for the same source supersedes the pending scan. Orphaned caches are removed by the worker, including after a restart. If a backup is restored without a pending cache, publication fails and the source can be scanned again.

The server keeps up to 500 file links per session, evicting the oldest first. Source identifiers are allocated from a persistent sequence and are not reused after a source is removed. File links and document details also refer to the published index revision, so a rescan invalidates references to the previous revision.

The PDF process is reused across documents. It can be replaced after a timeout, an error, a configured number of documents or a recycling threshold. Responses use a channel separate from library messages. The observed memory threshold uses Linux RSS sampling. It is not a hard limit and may miss short peaks.

The local agent shown in the GUI is a logical component of the current installation, not a remote service. Semantic search, embeddings, delegated computation and remote agents are not implemented. Search operators apply only to the text index.

The GUI, engine, local agent and text extractor have separate version identifiers, initially `0.1.0`. The GUI version is defined in `frontend/package.json`; the others are in `src/version_info.py`. GitHub builds embed the commit revision in the image. A local build may omit it. The database schema is not yet versioned and is shown as such. PyMuPDF and MuPDF versions are read from the installed library.

The interface uses Vue I18n catalogs in `frontend/src/locales`. English is the default, and the language selector saves the preference in the browser.

## API errors

Clients use `error_code` for decisions. Codes start with the domain, followed by the affected item when useful and the condition, as in `SCAN_ALREADY_ACTIVE` or `SOURCE_INDEX_CHANGED`. Use uppercase English words separated by underscores. Keep limits and field names in `error_params`, which is an empty object when no parameters apply.

```json
{"error_code": "AUTH_PASSWORD_TOO_SHORT", "error_params": {"min": 12}}
```

Add the same key and placeholders to all five GUI catalogs. Update the GUI and API together. Session handling depends on `AUTH_REQUIRED` (HTTP 401) and `AUTH_SESSION_INVALID` (HTTP 403). Invalid credentials have a separate code, `AUTH_INVALID_CREDENTIALS`.

Job states and extraction outcomes use their existing lowercase values. Activity history translates known older scan errors when reading the database. Unknown messages use `SCAN_FAILED` or `CLEANUP_FAILED`.

## Code map

- [HTTP API](../src/api.py) checks sessions and CSRF tokens before routing requests. [Core](../src/core.py) owns source configuration and the scan queue.
- [Worker](../src/lucea_engine/runner.py) claims jobs and recovers interrupted work. [Local indexing](../src/lucea_engine/local.py) stages changes and publishes the catalog and FTS rows together.
- [Source status](../src/lucea_engine/status.py) reads one snapshot for the dashboard. [Document explorer](../src/lucea_engine/documents.py) checks the revision before returning indexed text.
- [App.vue](../frontend/src/App.vue) coordinates navigation and session state. The [source summary](../frontend/src/SourceScan.vue) and [activity history](../frontend/src/ActivityPanel.vue) share [scan metrics](../frontend/src/ScanMetrics.vue) and [TypeScript models](../frontend/src/models.ts).
