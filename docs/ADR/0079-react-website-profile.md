# ADR-0079: React website stack profile

- Status: Accepted
- Date: 2026-11-29
- Implements: Step 9.35
- Extends: ADR-0048 (stack profiles), ADR-0057 (web UI projects), ADR-0078 (live preview)

## Context
- **Many requests are browser-only sites** (landing pages, calculators, games, personal trackers). They don't need a FastAPI server.
- **People ask for React by name.** The only web profile (`python-3.12-web`) allows plain HTML, CSS and JavaScript, with no frameworks.
- **Generated code is checked offline** in prebuilt images (ADR-0050). A framework needs its packages, a bundler and a browser in the image.

## Decision
- **Profile `node-24-react`** ("React website (Vite + React + TypeScript, Vitest)"):
  - **Packages:** react, react-dom, vite, @vitejs/plugin-react, typescript, vitest, jsdom, and Testing Library (react, jest-dom, user-event). Versions are pinned by `infrastructure/sandbox/node-24-react/package-lock.json`, resolved from the npm registry on 2026-11-29. Changing them means a new profile id.
  - **Shared files:** package.json, tsconfig.json, vite.config.ts, README.md. Tests go in `tests/`.
  - **Conventions:** root `index.html` loads `src/main.tsx`, which renders `App` from `src/App.tsx`. No backend and no external URLs; data lives in `src/`, with localStorage for what people add. Vitest uses jsdom; `tests/setup.ts` loads jest-dom. UI tasks own `src/` and need `ui_development`.
  - **Starter files (ADR-0061):** a minimal working project: package.json with the image's versions, tsconfig, vite config, index.html, main/App/styles, `vite-env.d.ts`, the test setup and one test.
- **Image `agentflow-sandbox/node-24-react:1`:**
  - Node 24, copied from the pinned `node:24-slim`, on the pinned `python:3.12-slim`.
  - Playwright 1.65.2 with headless Chromium. npm packages are installed with `npm ci --ignore-scripts` into `/opt/deps`.
  - The browser check is the same `ui_smoke.py` file as python-3.12-web's. The image builds from `infrastructure/sandbox` for that reason (`scripts/sandbox.ps1`, CI).
- **Checks:**
  - `typecheck` (`tsc -p . --noEmit`), `tests` (`vitest run`) and `build` (`vite build` into `/tmp/dist`).
  - `ui`: builds, then runs `ui_smoke.py --dist /tmp/dist --html index.html --page src/App.tsx`. That serves the built site with `python -m http.server` and runs the same page checks, screenshot and planned flows as web apps. Messages name `index.html` and `src/App.tsx`, so rework reaches their owners.
  - Each preinstalled package is linked into a real `node_modules` folder in the copy, because Vite and Vitest write caches there and the image is read-only.
- **The planner (`software_plan/v12`)** chooses `python-3.12-web` when a site needs a server (API, database, shared data), and `node-24-react` for React apps and browser-only sites. Both get `ui_flows`.
- **Live preview (ADR-0078)** also covers React. The app container builds the site and serves `/tmp/dist`. The gateway is unchanged, and the start job's limit rose to 180 s for the build.
- **Run guide:** `npm install`, `npm run dev`; setup: typecheck, test, build.

## Consequences
- **People can get React sites,** checked the same way as web apps: types, tests, build, browser, flows and screenshots. They can also preview them live.
- **The browser check script is shared** by two images; a change to it means rebuilding both.
- **The mock planner keeps choosing the first profile.** React plans come from real models (or tests).
