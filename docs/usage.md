# Usage

## Sources and scans

A source is a folder inside the mounted archive. On the **Sources** page, you can analyze its contents, optionally select extensions, and start a scan.

Scans are manual. Lucea Discover traverses the source and compares file metadata with the existing catalog. New or changed files are processed. The last published index remains searchable during a scan. Updates are published once the scan completes unless it requires approval. A failed scan leaves the previous index in place.

When a scanned folder has no entries and its branch previously contained indexed documents, the completed scan waits for approval and preserves the published index. Only the empty parent is reported when its former subfolders are missing. Check the archive and either approve the prepared scan or start a new one. Approval publishes what was observed during that scan, without extracting the documents again. Starting another scan discards the pending scan and its cache, then checks the current filesystem against the last published index.

The safeguard covers folders that are present and completely empty. It does not detect a missing folder when its parent is not empty, an empty-looking folder containing other entries, or removals caused by changing extension filters. A scan is not a filesystem snapshot, and files may change while approval is pending.

The interface refreshes activity approximately every five seconds while jobs are active and every 30 seconds when idle. Automatic refresh pauses while the browser tab is hidden and resumes when it becomes visible. Changes made in another session can take up to 30 seconds to appear when idle.

Comparison uses metadata rather than content hashes. A scan does not guarantee a snapshot of the entire source. Concurrent changes or remote filesystems may require another scan. Symbolic links are not followed.

## Formats and limits

- **PDF:** text is extracted with PyMuPDF/MuPDF. OCR is not available. Protected PDFs, PDFs without extractable text and extraction errors are reported. These files remain searchable by name.
- **TXT, Markdown, CSV, log, JSON, XML and HTML:** read as text. There is no format-specific structural extraction for HTML or XML.
- **Other formats:** searchable by name, without content extraction.

The default size limits are 64 MiB for PDFs and 8 MiB for text files. You can change them in the local agent or source settings. PDFs also have limits of 2,000 pages and 8 MiB of extracted text. Increasing the size limit lets the next scan retry files previously excluded for size. Lowering it does not automatically remove content already indexed.

The default text encoding is UTF-8. If decoding with the selected encoding fails, Lucea Discover can estimate the encoding for that file. An estimate does not guarantee correct text, and uncertain cases are flagged. Changing the configured encoding causes text files to be processed again on the next scan.

## Search

The current search is text-based and uses published names and content. Queries can contain:

| Example | Meaning |
|---|---|
| `solar energy` | Both words, including when they are not adjacent |
| `"solar energy"` | A phrase with consecutive terms in that order |
| `solar OR photovoltaic` | Either alternative |
| `solar -camper` | Exclude documents containing `camper` |
| `batter*` | Words starting with `batter` |

Adjacent words are combined before `OR`. Exclusions apply to the entire query. Phrases follow FTS5 tokenization, which can normalize accents and punctuation. Regular expressions are not supported. Search returns at most 100 results.

Filters cover the source, relative folder, extensions and file modification date. Dates are inclusive and use the browser's time zone. Metadata comes from the index, rather than a live read of the file.

## Explore the index

Under **Sources → Explore documents**, you can filter the list, inspect each file's status and read the text published in the index. Filters can overlap. For example, a file with an estimated encoding can have searchable content and still need review. The word check follows the same rules as text search. The link to the original opens the file currently in the archive.

When removing a source, you can also request deletion of its indexed data. If you retain the indexes, you can delete them later from the list of removed sources. Deletion is logical, so space in the SQLite file may remain allocated. Original documents are not deleted.

Choose the interface language on the sign-in screen or in the user menu in the upper-right corner. English is the default and the preference is stored in the browser. English, Italian, French, German and Spanish are available. Interface translations do not change indexed documents.
