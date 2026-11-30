# Submission tooling

Scripts that generated this submission, kept so every artifact can be regenerated. None of them is part of the application, and they add no dependency to it.

| Script | Produces | Requirements |
|---|---|---|
| `generate_reference_docs.py` | `05_API_Documentation/` (from the OpenAPI schema) and the table reference in `06_Database_Design/` (from SQLAlchemy metadata) | `cd backend; uv run python ../submission/tools/generate_reference_docs.py` |
| `capture_screenshots.mjs` | `11_User_Documentation/screenshots/0*.png` from the running stack (registers a demo account) | Node, `puppeteer-core`, Edge or Chrome; `scripts/dev.ps1 up` |
| `build_pdfs.mjs` | `dist/pdf/*.pdf` (cover, contents, page numbers, embedded diagrams) | Node, `marked`, `puppeteer-core`, Edge or Chrome |
| `build_deck.js` | `dist/presentation/Project_Presentation.pptx` | Node, `pptxgenjs`; the theme helper `apply_theme.js` from the PPTX skill (path passed as the 2nd argument) |
| `package_submission.py` | `dist/Project_Source_Code.zip`, `dist/Complete_Project_Submission.zip`, with a denylist and secret scan | Python 3, Git |

Install the Node tools into any scratch folder (`npm install puppeteer-core marked pptxgenjs @mermaid-js/mermaid-cli`) and run the scripts from there. The diagrams are rendered as described in `03_System_Architecture/diagrams/README.md`.
