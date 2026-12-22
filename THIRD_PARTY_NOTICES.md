# Third-party components

Lucea Discover uses software distributed under its own licenses. This document highlights the main components and is not a complete inventory of transitive dependencies or system libraries in the image.

The Lucea Discover project itself is licensed under [GNU AGPL version 3 only](LICENSE) (`AGPL-3.0-only`). Third-party components retain their own licenses.

- **PyMuPDF / MuPDF:** distributed by Artifex under GNU AGPLv3 or a commercial license. The open-source distribution of Lucea Discover uses PyMuPDF under AGPLv3. Source and information: [PyMuPDF](https://github.com/pymupdf/PyMuPDF), [MuPDF](https://mupdf.com/).
- **pymupdf-layout and pymupdf4llm 2.2:** empty compatibility packages installed by PyMuPDF 2.2. Their code is included in PyMuPDF. The empty packages' metadata does not declare a license. See [pymupdf-layout 2.2](https://pypi.org/project/pymupdf-layout/2.2/) and [pymupdf4llm 2.2](https://pypi.org/project/pymupdf4llm/2.2/). Earlier Layout releases had different terms and must be assessed separately.
- **chardet 5.2.0:** character-encoding detection, distributed under LGPL. The installed package contains the LGPL 2.1 text. [Source and license](https://github.com/chardet/chardet/tree/5.2.0).
- **Vue:** MIT license. Its license and attribution are in [docs/licenses/Vue-MIT.txt](docs/licenses/Vue-MIT.txt), also included in the container image. The frontend build generates notices for bundled dependencies, including Vue I18n, in `/app/static/.vite/license.md`.

Python packages may install additional dependencies, including numerical processing components. The frontend build uses further dependencies listed in `frontend/package-lock.json`. The image retains license files included by the packages, and published builds include an SBOM. Review the distribution's provenance, licenses and attribution requirements, including native and system libraries, when preparing releases.
