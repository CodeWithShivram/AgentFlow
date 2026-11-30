# Submission Progress

| Phase | Status | Outputs |
|---|---|---|
| 1 Repository discovery | DONE | `00_Project_Discovery/PROJECT_DISCOVERY.md` |
| 2 Portfolio documentation | DONE | `01_Project_Overview/` (7), `02_Requirements/SRS.md`, `03_System_Architecture/HLD.md`, `04_Technical_Design/LLD.md`, `05_API_Documentation/` (generated + `openapi.json`), `06_Database_Design/DATABASE_DESIGN.md` (generated tables) |
| 3 Architecture diagrams | DONE | 16 `.mmd` sources (14 diagram types) + SVG + PNG, `diagrams/README.md` |
| 4 Developer documentation | DONE | `07_Implementation_Guide/DEVELOPER_GUIDE.md`; root `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md`; `CHANGELOG.md` extended (Unreleased); `.env.example` already sanitized (unchanged) |
| 5 Testing and QA | DONE | `08_Testing_And_Quality/` (6 docs + `evidence/`): backend 1,496 passed / 2 skipped; frontend 226 passed; Playwright 18 passed; pip-audit clean; npm audit 7 moderate (dev-only) |
| 6 Security documentation | DONE | `09_Security/SECURITY_ASSESSMENT.md` (threat model, OWASP mapping, scans) |
| 7 Deployment and DevOps | DONE | `10_Deployment_And_DevOps/` (5 docs) |
| 8 User documentation | DONE | `11_User_Documentation/` (5 docs + 11 real screenshots) |
| 9 GitHub portfolio optimisation | DONE | New `README.md` (21 sections, CI badges); old README body moved verbatim to `docs/REFERENCE.md`; `13_Portfolio_Assets/PORTFOLIO_DESCRIPTION.md` |
| 10 PDF documentation | DONE | `dist/pdf/` 12 PDFs, 0 broken images |
| 11 PowerPoint | DONE (visual QA partial) | `dist/presentation/Project_Presentation.pptx`, 20 slides; validator passed; geometry check clean; no renderer available for image QA |
| 12 Final report | DONE | `14_Final_Reports/FINAL_PROJECT_REPORT.md`, `dist/pdf/Final_Project_Report.pdf` |
| 13 Source ZIP | DONE | `dist/Project_Source_Code.zip` |
| 14 Submission ZIP | DONE | `dist/Complete_Project_Submission.zip`, `dist/SUBMISSION_README.md` |
| 15 Final validation | DONE | `FINAL_DELIVERY_VALIDATION.md` |

## Errors encountered and how they were handled
1. **Mermaid parse error** in the login sequence (`;` in a message): fixed and re-rendered.
2. **API generator:** it found no routes, because this FastAPI version includes routers lazily. It now walks them and matches by method, path suffix and handler name.
3. **Wrong guesses corrected after checking the code:**
   - ADR file names in the changelog;
   - two table names;
   - the requirement count (38, not 40);
   - several test names in `TEST_CASES.md`;
   - the claim "no UI end-to-end tests" (an 18-journey Playwright suite exists, and was run).
4. **Security claims verified against code:** SameSite flags, docs disabled in production, rate-limit keys, refresh-token reuse. The SSRF statement was corrected: no catalog tool is implemented.
5. **End-to-end runs:** attempt 1 failed when the machine paused for 46 minutes during start-up; attempt 2 failed because the shell's working directory was inside the folder the suite deletes; attempt 3 passed 18/18.
6. **Image build:** the PDF check needed Pillow; added in a throwaway environment.
7. **Secret scan:** it flagged deliberate fake fixtures (scanner tests). They are allowed by exact fake value, not by file. Real `.env` values were checked separately: zero hits.

## Notes
- **Tooling:** installed outside the repository, in a scratch folder: puppeteer-core with Microsoft Edge (headless) for screenshots and PDF printing, @mermaid-js/mermaid-cli 12.2 for diagrams, marked 18 for Markdown, and pptxgenjs 4.0.1 for the presentation. The scripts are copied to `submission/tools/`.
- **Demo accounts:** two `portfolio-demo-…@example.com` accounts (workspace "Portfolio demo") were created in the local database for the screenshots.
- **Git:** no Git commits or pushes were made. The repository changes for this submission (README, root community docs, `docs/REFERENCE.md`, `CHANGELOG.md`, `submission/`, `dist/`) are left uncommitted for review.
