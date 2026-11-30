# Architecture diagrams

Sixteen Mermaid sources covering 14 diagram types. Every diagram was drawn from the code (routers, services, models, state machine, worker routes, CI files), not from intent. Rendered versions are in `svg/` (scalable, for documents) and `png/` (2× raster, for slides).

| # | File | Diagram | What it shows |
|---|---|---|---|
| 1 | `01_system_context.mmd` | System context | People, operator, AgentFlow, model providers, Docker, GitHub |
| 2 | `02_high_level_architecture.mmd` | High-level architecture | Next.js → FastAPI (routes, services, engine, autopilot) → PostgreSQL/Redis → Celery jobs → gateway, sandbox, storage |
| 3 | `03_component_diagram.mmd` | Component diagram | Backend packages and their dependencies |
| 4 | `04_use_cases.mmd` | UML use cases | Viewer, member, admin and platform use cases with role inheritance |
| 5 | `05_class_diagram.mmd` | UML class diagram | Core entities plus `ModelGateway` and the `KeyStore` interface |
| 6 | `06a_sequence_project_build.mmd` | UML sequence | One prompt to a verified ZIP, with fix rounds |
| 6 | `06b_sequence_login.mmd` | UML sequence | Sign-in: rate limit, Argon2id, cookies, RLS |
| 6 | `06c_sequence_model_failover.mmd` | UML sequence | Model call with job routing, key rest and failover |
| 7 | `07_activity_integration_gate.mmd` | Activity diagram | The integration gate: sandbox checks, pass, fix rounds, block |
| 8 | `08_dfd_level0.mmd` | DFD level 0 | AgentFlow as one process with its external entities |
| 9 | `09_dfd_level1.mmd` | DFD level 1 | Six processes and six data stores |
| 10 | `10_entity_relationship.mmd` | ER diagram | Core tables and relationships (full list in `06_Database_Design`) |
| 11 | `11_deployment.mmd` | Deployment | Processes, Docker containers, ports, live-preview networks |
| 12 | `12_auth_flow.mmd` | Auth flow | CSRF, JWT cookie, membership (404), role, RLS |
| 13 | `13_cicd_pipeline.mmd` | CI/CD pipeline | `backend-ci.yml` and `frontend-ci.yml` steps |
| 14 | `14_project_lifecycle.mmd` | Critical workflow | Workflow state machine (from `app/workflows/state_machine.py`) |

## Regenerating

Requires Node.js and a Chromium-based browser (Edge or Chrome).

```bash
npm install @mermaid-js/mermaid-cli puppeteer-core
# puppeteer.json: {"executablePath": "<path to msedge.exe or chrome>"}
npx mmdc -p puppeteer.json -i 02_high_level_architecture.mmd -o svg/02_high_level_architecture.svg -b white
npx mmdc -p puppeteer.json -i 02_high_level_architecture.mmd -o png/02_high_level_architecture.png -b white -s 2
```

GitHub also renders Mermaid directly in Markdown, so the `.mmd` sources can be pasted into a ```` ```mermaid ```` block.

## Validation

All 16 sources were parsed and rendered by Mermaid CLI 12.2 (Mermaid 12.4) without errors. One parse error (a `;` inside a sequence message) was found and fixed. The PNGs were checked visually.
