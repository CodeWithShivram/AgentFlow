// Builds dist/presentation/Project_Presentation.pptx (structured deck: theme, layouts, sections).
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");
const { applyTheme } = require(process.argv[3]);

const ROOT = path.resolve(process.argv[2]);
const SUB = path.join(ROOT, "submission");
const OUT_DIR = path.join(ROOT, "dist", "presentation");
fs.mkdirSync(OUT_DIR, { recursive: true });
const OUT = path.join(OUT_DIR, "Project_Presentation.pptx");
const DIAG = (n) => path.join(SUB, "03_System_Architecture", "diagrams", "png", n);
const SHOT = (n) => path.join(SUB, "11_User_Documentation", "screenshots", n);

const THEME = {
  name: "AgentFlow Navy",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "0B1F3A", lt1: "FFFFFF", dk2: "1F3A5F", lt2: "EEF3F8",
    accent1: "0E9F8E", accent2: "F59E0B", accent3: "3B6EA8", accent4: "64748B",
    accent5: "CDEFEA", accent6: "FDECC8", hlink: "0E7C6F", folHlink: "6B4FA0",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.title = "AgentFlow — Portfolio Presentation";
pres.author = "AgentFlow project";
pres.subject = "Multi-agent AI orchestration platform";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333;

// --- Layouts -----------------------------------------------------------------------------
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.3, w: 11.7, h: 1.4, fontSize: 54, bold: true, color: C.background1, valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.85, w: 10.5, h: 1.6, fontSize: 22, color: C.accent5, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 34, bold: true, color: C.text1, valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "AgentFlow", options: { x: 0.6, y: 7.0, w: 4, h: 0.3, fontSize: 10, color: C.accent4, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: HEX.accent4, align: "right" },
});

// --- Helpers -----------------------------------------------------------------------------
let n = 0;
const content = (section, title, notes) => {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  s.addNotes(notes);
  n += 1;
  return s;
};
const text = (s, value, o) => s.addText(value, { isTextBox: true, margin: 0, fontSize: 16, color: C.text2, valign: "top", ...o });
const card = (s, x, y, w, h, name, fill = C.background2) =>
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill }, objectName: name });
const badge = (s, x, y, label, fill = C.accent1, name = "badge") => {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.55, h: 0.55, fill: { color: fill }, line: { color: fill }, objectName: `${name} circle` });
  s.addText(label, { isTextBox: true, x, y, w: 0.55, h: 0.55, align: "center", valign: "middle", fontSize: 16, bold: true, color: C.background1, margin: 0, objectName: `${name} number` });
};
const image = (s, file, box, name) => {
  // Fit inside box keeping the aspect ratio (dimensions read from the PNG header).
  const buf = fs.readFileSync(file);
  const iw = buf.readUInt32BE(16), ih = buf.readUInt32BE(20);
  const scale = Math.min(box.w / iw, box.h / ih);
  const w = iw * scale, h = ih * scale;
  s.addImage({ path: file, x: box.x + (box.w - w) / 2, y: box.y + (box.h - h) / 2, w, h, altText: name, objectName: name });
};
const stat = (s, x, y, value, label, name, w = 2.85) => {
  card(s, x, y, w, 1.75, `${name} card`);
  text(s, value, { x: x + 0.25, y: y + 0.2, w: w - 0.5, h: 0.85, fontSize: 40, bold: true, color: C.accent1, fontFace: THEME.headFontFace, objectName: `${name} value` });
  text(s, label, { x: x + 0.25, y: y + 1.05, w: w - 0.5, h: 0.6, fontSize: 14, color: C.text2, objectName: `${name} label` });
};
const bullets = (s, items, o) =>
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })), {
    isTextBox: true, margin: 0, fontSize: 16, color: C.text2, paraSpaceAfter: 8, valign: "top", ...o,
  });

// 1 — Title
pres.addSection({ title: "Introduction" });
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Introduction" });
  s.addText("AgentFlow", { placeholder: "title" });
  s.addText("From one prompt to planned, verified, sandbox-tested software: a self-hosted multi-agent AI platform", { placeholder: "body" });
  text(s, "Portfolio presentation · 2026-11-29 · github.com/CodeWithShivram/AgentFlow", { x: 0.8, y: 6.4, w: 11, h: 0.4, fontSize: 14, color: C.accent5, objectName: "meta" });
  s.addNotes("AgentFlow is a self-hosted platform where specialised AI agents plan, build and fix software, but the platform, not the AI, decides when the work is done. This talk covers the problem, the design, how it is verified and tested, and what is still open.");
  n += 1;
}

// 2 — Overview
{
  const s = content("Introduction", "Project overview", "Four numbers that show the scope. All measured on the final commit: 85 implementation steps, 97 API operations, 37 database tables and 83 architecture decision records. Built between 7 and 29 November 2026 in 97 commits.");
  text(s, "A modular monolith that turns requests into verified work by specialised AI agents, and generates tested, downloadable software projects.", { x: 0.6, y: 1.45, w: 12.1, h: 0.8, fontSize: 18 });
  [["85", "implementation steps completed"], ["97", "API operations (81 paths)"], ["37", "database tables, 45 migrations"], ["83", "architecture decision records"]]
    .forEach(([v, l], i) => stat(s, 0.6 + i * 3.08, 2.6, v, l, `stat ${i + 1}`));
  text(s, "Python 3.12 · FastAPI · Celery · PostgreSQL 18 (RLS) · Redis · LangGraph · LiteLLM · Next.js 16 · React 19 · Docker", { x: 0.6, y: 4.85, w: 12.1, h: 0.5, fontSize: 15, color: C.accent4, objectName: "stack line" });
}

// 3 — Problem
{
  const s = content("Introduction", "One model call is not finished work", "Six gaps between 'the model wrote something' and 'this is finished, tested and safe': structure, verification, isolation of generated code, oversight, cost control, and fragile access to providers.");
  const items = [
    ["No structure", "Large requests need decomposition, dependencies, parallel work"],
    ["No verification", "Models report success confidently; nothing checks it"],
    ["No safety boundary", "Generated code runs wherever it is pasted"],
    ["No oversight", "Teams need approvals, roles, audit trails"],
    ["No cost control", "Spend must be recorded and bounded"],
    ["Fragile access", "One rate-limited key stops all work"],
  ];
  items.forEach(([h, d], i) => {
    const x = 0.6 + (i % 3) * 4.1, y = 1.55 + Math.floor(i / 3) * 2.6;
    card(s, x, y, 3.85, 2.3, `problem ${i + 1}`);
    badge(s, x + 0.3, y + 0.3, String(i + 1), C.accent2, `problem ${i + 1}`);
    text(s, h, { x: x + 1.0, y: y + 0.33, w: 2.65, h: 0.5, fontSize: 19, bold: true, color: C.text1 });
    text(s, d, { x: x + 0.3, y: y + 1.05, w: 3.3, h: 1.05, fontSize: 15 });
  });
}

// 4 — Objectives
{
  const s = content("Introduction", "Objectives and what was achieved", "Eight of the objectives were achieved and verified by tests. The ninth, hosted multi-user readiness, is honestly not done: it needs the security review, backups and three open decisions about proxy IPs, same-host cookies and the schema owner.");
  bullets(s, [
    "Plan requests as validated, versioned task graphs",
    "Execute with specialised agents, in parallel, within limits",
    "Accept only platform-verified results",
    "Keep people in control: approvals, roles, budgets",
    "Record every model call and its cost honestly",
    "Generate software that passes real sandbox checks",
    "Isolate tenants in the database (row-level security)",
    "Bring-your-own model keys with failover",
  ], { x: 0.6, y: 1.55, w: 7.3, h: 5.2 });
  card(s, 8.4, 1.55, 4.3, 2.4, "achieved card", C.accent5);
  text(s, "8 of 9", { x: 8.7, y: 1.75, w: 3.7, h: 0.9, fontSize: 44, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
  text(s, "objectives achieved and covered by tests", { x: 8.7, y: 2.75, w: 3.7, h: 0.9, fontSize: 15 });
  card(s, 8.4, 4.2, 4.3, 2.4, "open card", C.accent6);
  text(s, "Not yet", { x: 8.7, y: 4.4, w: 3.7, h: 0.7, fontSize: 30, bold: true, color: C.text1, fontFace: THEME.headFontFace });
  text(s, "hosted multi-user readiness (Steps 8.5–8.7)", { x: 8.7, y: 5.2, w: 3.7, h: 0.9, fontSize: 15 });
}

// 5 — Solution
pres.addSection({ title: "Solution" });
{
  const s = content("Solution", "Proposed solution: a pipeline the platform controls", "The flow every software project follows. Agents only propose; the platform validates plans, verifies results, applies files to Git, runs the checks in a sandbox, and packages the result. Failing checks go back to the owners of the failing files for bounded automatic fixes.");
  const steps = [["Analyse", "questions when unclear"], ["Plan", "validated task graph"], ["Approve", "policy and roles"], ["Build", "agents write files"], ["Verify", "rules + AI review"], ["Check", "sandboxed tests, build, browser"], ["Package", "verified ZIP, preview"]];
  steps.forEach(([h, d], i) => {
    const x = 0.6 + i * 1.75;
    s.addShape(pres.shapes.CHEVRON, { x, y: 2.2, w: 1.7, h: 1.1, fill: { color: i === 5 ? C.accent2 : C.accent1 }, line: { color: C.background1 }, objectName: `step ${i + 1}` });
    text(s, h, { x: x + 0.25, y: 2.2, w: 1.25, h: 1.1, fontSize: 15, bold: true, color: C.background1, align: "center", valign: "middle" });
    text(s, d, { x: x + 0.05, y: 3.5, w: 1.6, h: 0.9, fontSize: 13, align: "center" });
  });
  card(s, 0.6, 4.75, 12.1, 1.7, "fix loop card");
  text(s, "Failing checks → fix tasks for the owners of the failing files (one joint task for code and its tests), at most 2 rounds per resume, then the project waits for a person.", { x: 0.95, y: 5.0, w: 11.4, h: 1.2, fontSize: 17, color: C.text1 });
}

// 6 — Features
{
  const s = content("Solution", "Key features", "Six feature groups, all implemented and covered by tests. On the right is a real app AgentFlow generated: a React tip calculator, captured by AgentFlow's own browser check after it ran a planned user flow.");
  const f = [
    ["Planning", "Analysis, questions, versioned DAG plans"],
    ["Execution", "Parallel scheduling, retries, recovery"],
    ["Verification", "Rules + independent review; DB-enforced"],
    ["Software projects", "4 stacks, sandbox gate, fixes, ZIPs, preview"],
    ["Control", "Roles, approvals, budgets, audit"],
    ["Model keys", "Encrypted, ordered failover, model per job"],
  ];
  f.forEach(([h, d], i) => {
    const x = 0.6 + (i % 2) * 3.65, y = 1.5 + Math.floor(i / 2) * 1.8;
    card(s, x, y, 3.45, 1.6, `feature ${i + 1}`);
    text(s, h, { x: x + 0.25, y: y + 0.2, w: 3.0, h: 0.45, fontSize: 17, bold: true, color: C.text1 });
    text(s, d, { x: x + 0.25, y: y + 0.7, w: 3.0, h: 0.8, fontSize: 14 });
  });
  image(s, SHOT("generated-tip-calculator-flow-1.png"), { x: 8.1, y: 1.5, w: 4.6, h: 3.4 }, "Generated tip calculator screenshot");
  text(s, "Generated and tested by AgentFlow (React stack)", { x: 8.1, y: 5.0, w: 4.6, h: 0.4, fontSize: 12, color: C.accent4, align: "center" });
}

// 7 — Stack
{
  const s = content("Solution", "Technology stack", "Chosen for correctness and operability by one developer: typed Python and TypeScript throughout, PostgreSQL as the single source of truth, Celery for background work, and Docker for both infrastructure and isolation.");
  const rows = [
    ["Backend", "Python 3.12 · FastAPI · Pydantic 2 · SQLAlchemy 2.1 · Alembic"],
    ["Background work", "Celery 5.7 · Redis 8 · transactional outbox · LangGraph"],
    ["Data", "PostgreSQL 18 with row-level security"],
    ["AI models", "LiteLLM (Gemini, Anthropic, OpenAI) · mock provider for tests"],
    ["Frontend", "Next.js 16 · React 19 · TypeScript strict · Tailwind · TanStack Query"],
    ["Execution", "Docker sandbox images: Python, FastAPI + Chromium, Node, React"],
    ["Quality", "ruff · mypy strict · pytest-xdist · Vitest · Playwright · GitHub Actions"],
  ];
  rows.forEach(([k, v], i) => {
    const y = 1.5 + i * 0.75;
    card(s, 0.6, y, 12.1, 0.62, `stack row ${i + 1}`, i % 2 ? C.background1 : C.background2);
    text(s, k, { x: 0.85, y, w: 2.6, h: 0.62, fontSize: 16, bold: true, color: C.accent1, valign: "middle" });
    text(s, v, { x: 3.5, y, w: 9.0, h: 0.62, fontSize: 15, valign: "middle" });
  });
}

// 8 — Architecture
pres.addSection({ title: "Architecture" });
{
  const s = content("Architecture", "System architecture", "A modular monolith with three process types: the API, which never calls models or the broker; Celery workers, which do all slow or risky work; and Beat. PostgreSQL is the single source of truth; Redis is transport only. Generated code only ever runs in Docker sandboxes.");
  image(s, DIAG("01_system_context.png"), { x: 0.6, y: 1.45, w: 12.1, h: 3.4 }, "System context diagram");
  [["API never calls models", "only writes state + outbox rows"], ["Workers do the risky work", "models, sandbox, packaging"], ["PostgreSQL is the truth", "RLS, events, outbox; Redis is transport"]]
    .forEach(([h, d], i) => {
      const x = 0.6 + i * 4.1;
      card(s, x, 5.1, 3.85, 1.55, `arch point ${i + 1}`);
      text(s, h, { x: x + 0.25, y: 5.25, w: 3.4, h: 0.5, fontSize: 16, bold: true, color: C.text1 });
      text(s, d, { x: x + 0.25, y: 5.8, w: 3.4, h: 0.7, fontSize: 14 });
    });
}

// 9 — Components
{
  const s = content("Architecture", "Component architecture", "Backend packages and their dependencies. Routes validate HTTP and call services; services own the rules; only the workflow engine changes status; workers run planning, execution, verification and project jobs; all model calls go through the gateway.");
  image(s, DIAG("03_component_diagram.png"), { x: 0.6, y: 1.4, w: 12.1, h: 5.4 }, "Component diagram");
}

// 10 — Database
{
  const s = content("Architecture", "Database design", "37 tables in 45 reviewed migrations. Every workspace table has row-level security; composite foreign keys stop cross-workspace references; history is append-only; and a trigger ensures only verified tasks can complete.");
  image(s, DIAG("10_entity_relationship.png"), { x: 0.6, y: 1.4, w: 7.4, h: 5.4 }, "Entity relationship diagram");
  bullets(s, [
    "37 tables · 45 migrations · alembic check in CI",
    "Row-level security on every workspace table",
    "Composite FKs block cross-workspace rows",
    "Append-only events, plans, decisions",
    "Trigger: only verified tasks complete",
  ], { x: 8.3, y: 1.6, w: 4.4, h: 5.0, fontSize: 16 });
}

// 11 — Workflow
{
  const s = content("Architecture", "Major workflow: one prompt to a verified ZIP", "The sequence for a software project with Build it for me: the API's autopilot takes the steps as the person, workers plan and build, verification accepts results, the platform applies files to Git, the sandbox runs the checks, and a verified ZIP is packaged. Failures loop back as fix tasks.");
  image(s, DIAG("06a_sequence_project_build.png"), { x: 0.6, y: 1.4, w: 12.1, h: 5.4 }, "Project build sequence diagram");
}

// 12 — API
{
  const s = content("Architecture", "API and integrations", "97 operations under /api/v1, documented from the live OpenAPI schema. The chart shows the minimum access each operation needs, read from its role dependency in code. External integrations are only model providers through LiteLLM, and Docker.");
  s.addChart(pres.charts.BAR, [{ name: "Operations", labels: ["Public", "Any signed-in user", "Viewer+", "Member+", "Admin+"], values: [8, 5, 38, 24, 22] }], {
    x: 0.6, y: 1.45, w: 7.2, h: 5.2, barDir: "bar", showTitle: true, title: "API operations by minimum access", titleFontSize: 16, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "outEnd", dataLabelColor: HEX.dk2, dataLabelFontSize: 13, dataLabelFontFace: "+mn-lt",
    chartColors: [HEX.accent1], catAxisLabelColor: HEX.dk2, valAxisLabelColor: HEX.accent4, catAxisLabelFontSize: 13, valAxisLabelFontSize: 11,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", valGridLine: { color: "DCE3EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
  });
  card(s, 8.2, 1.45, 4.5, 5.2, "integrations card");
  text(s, "Integrations", { x: 8.5, y: 1.65, w: 3.9, h: 0.5, fontSize: 19, bold: true, color: C.text1 });
  bullets(s, ["Model providers via LiteLLM (HTTPS)", "Docker Engine: data, sandbox, previews", "GitHub Actions CI", "Cookie auth + CSRF on every unsafe call", "Errors: stable codes, never echo input"], { x: 8.5, y: 2.3, w: 3.95, h: 4.2, fontSize: 15 });
}

// 13 — Security
pres.addSection({ title: "Quality and security" });
{
  const s = content("Quality and security", "Security architecture: defence in layers", "Five independent layers. Even if an application role check had a bug, PostgreSQL row-level security would still stop cross-tenant reads, and generated code never runs outside the sandbox. This is a design review plus scans, not a formal audit.");
  const layers = [
    ["Sessions", "Argon2id · HttpOnly cookies · rotation + reuse detection · CSRF · rate limits"],
    ["Access", "Role per route (404 to non-members) + PostgreSQL row-level security"],
    ["Secrets", "AES-256-GCM model keys · hashed tokens · redacted logs · secret-scanned ZIPs"],
    ["Untrusted AI output", "Delimited prompts · schema validation · platform-owned verification"],
    ["Generated code", "No network · read-only · non-root · no capabilities · limits · isolated previews"],
  ];
  layers.forEach(([h, d], i) => {
    const y = 1.45 + i * 1.07;
    card(s, 0.6, y, 12.1, 0.92, `layer ${i + 1}`, i % 2 ? C.background1 : C.background2);
    badge(s, 0.85, y + 0.19, String(i + 1), C.accent1, `layer ${i + 1}`);
    text(s, h, { x: 1.65, y, w: 3.1, h: 0.92, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
    text(s, d, { x: 4.8, y, w: 7.7, h: 0.92, fontSize: 15, valign: "middle" });
  });
}

// 14 — Implementation highlights
{
  const s = content("Quality and security", "Implementation highlights", "Highlights from the final stage. Live previews run on an internal Docker network behind a localhost-only relay. Workspace model keys are encrypted and fail over automatically. Fixes for code and its tests are joined into one task. A build-quality panel measures first-time pass rates. The screenshot is the real project page.");
  bullets(s, [
    "Transactional outbox + idempotent jobs + recovery sweep",
    "Live preview: internal network, localhost-only relay, 15-min expiry",
    "Model keys: AES-GCM, ordered failover, rests, model per job",
    "Joint fixes for code and its tests; attention and stall detection",
    "Build-quality panel: first-time pass rate per stack",
  ], { x: 0.6, y: 1.5, w: 5.6, h: 5.2, fontSize: 16 });
  image(s, SHOT("05-project-page.png"), { x: 6.5, y: 1.5, w: 6.2, h: 4.4 }, "AgentFlow project page screenshot");
  text(s, "AgentFlow project page (captured 2026-11-29)", { x: 6.5, y: 6.0, w: 6.2, h: 0.4, fontSize: 12, color: C.accent4, align: "center" });
}

// 15 — Testing
{
  const s = content("Quality and security", "Testing strategy and actual results", "All numbers are from the run on 29 November 2026, including 18 Playwright end-to-end journeys in a real browser. Integration tests use real PostgreSQL, Redis and Docker; paid models are never called in tests. Coverage, load tests and penetration tests were not performed, and the slide says so.");
  s.addChart(pres.charts.BAR, [{ name: "Passed", labels: ["Backend unit", "Backend integration", "Frontend (Vitest)", "End-to-end (Playwright)"], values: [1015, 481, 226, 18] }], {
    x: 0.6, y: 1.45, w: 6.6, h: 5.2, barDir: "col", showTitle: true, title: "Tests passed (2026-11-29)", titleFontSize: 16, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "outEnd", dataLabelColor: HEX.dk2, dataLabelFontSize: 13, dataLabelFontFace: "+mn-lt",
    chartColors: [HEX.accent1], catAxisLabelColor: HEX.dk2, valAxisLabelColor: HEX.accent4, catAxisLabelFontSize: 13, valAxisLabelFontSize: 11,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", valGridLine: { color: "DCE3EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
  });
  stat(s, 7.6, 1.45, "0", "failed tests (1,740 passed, 2 skipped)", "failed", 2.5);
  stat(s, 10.25, 1.45, "Clean", "ruff, mypy strict, ESLint, tsc, build", "static", 2.45);
  card(s, 7.6, 3.5, 5.25, 3.15, "not measured card", C.accent6);
  text(s, "Not measured", { x: 7.9, y: 3.7, w: 4.7, h: 0.5, fontSize: 19, bold: true, color: C.text1 });
  bullets(s, ["Code coverage (no tool configured)", "Load and performance (Step 8.5)", "Penetration testing / formal audit"], { x: 7.9, y: 4.35, w: 4.7, h: 2.1, fontSize: 15 });
}

// 16 — Deployment
{
  const s = content("Quality and security", "Deployment architecture", "Today one script starts the whole stack on a single host: Docker Compose for PostgreSQL and Redis, then the API, worker, Beat and web app. Production deployment is designed but not implemented: a single Linux VM behind TLS on one host name, with backups.");
  image(s, DIAG("11_deployment.png"), { x: 0.6, y: 1.4, w: 5.6, h: 5.4 }, "Deployment diagram");
  card(s, 6.6, 1.5, 6.1, 2.3, "today card", C.accent5);
  text(s, "Today: single host", { x: 6.9, y: 1.7, w: 5.5, h: 0.5, fontSize: 19, bold: true, color: C.text1 });
  text(s, "scripts/dev.ps1 up → Compose (PostgreSQL, Redis), migrations, roles, seed, then API :8010, worker, Beat, web :3000", { x: 6.9, y: 2.25, w: 5.5, h: 1.4, fontSize: 15 });
  card(s, 6.6, 4.05, 6.1, 2.6, "next card", C.accent6);
  text(s, "Next: hosted (Step 8.7)", { x: 6.9, y: 4.25, w: 5.5, h: 0.5, fontSize: 19, bold: true, color: C.text1 });
  text(s, "Linux VM · reverse proxy with TLS on one host name · backups · monitoring · OD-14/19/20 resolved first", { x: 6.9, y: 4.8, w: 5.5, h: 1.6, fontSize: 15 });
}

// 17 — Challenges
pres.addSection({ title: "Outlook" });
{
  const s = content("Outlook", "Challenges and solutions", "Four engineering problems that shaped the design, each solved by a platform mechanism rather than by trusting the model.");
  const rows = [
    ["Agents grading their own work", "Platform verification + database trigger on completion"],
    ["Lost or duplicated background work", "Transactional outbox, idempotent inbox, recovery sweep"],
    ["Running untrusted generated code", "Offline hardened sandbox; previews on internal networks"],
    ["Fixes bouncing between agents", "Joint fixes, flows as shared spec, build-quality measurement"],
  ];
  text(s, "Challenge", { x: 0.85, y: 1.45, w: 5, h: 0.45, fontSize: 15, bold: true, color: C.accent4 });
  text(s, "Solution", { x: 6.85, y: 1.45, w: 5, h: 0.45, fontSize: 15, bold: true, color: C.accent4 });
  rows.forEach(([c, sol], i) => {
    const y = 2.0 + i * 1.18;
    card(s, 0.6, y, 5.8, 1.0, `challenge ${i + 1}`, C.accent6);
    text(s, c, { x: 0.85, y, w: 5.4, h: 1.0, fontSize: 16, bold: true, color: C.text1, valign: "middle" });
    s.addShape(pres.shapes.RIGHT_ARROW, { x: 6.45, y: y + 0.3, w: 0.35, h: 0.4, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: `arrow ${i + 1}` });
    card(s, 6.85, y, 5.85, 1.0, `solution ${i + 1}`, C.accent5);
    text(s, sol, { x: 7.1, y, w: 5.45, h: 1.0, fontSize: 16, color: C.text1, valign: "middle" });
  });
}

// 18 — Roadmap
{
  const s = content("Outlook", "Roadmap", "The roadmap is ordered by risk: hosting prerequisites first (security review, backups, deployment design), then everyday product improvements.");
  const steps = [["8.5", "Security review and load tests"], ["8.6", "Backups and runbooks"], ["8.7", "Production deployment design"], ["Next", "Plan approval on the project page"], ["Then", "Code browser, push to GitHub, per-key limits"]];
  s.addShape(pres.shapes.LINE, { x: 1.0, y: 3.2, w: 11.3, h: 0, line: { color: HEX.accent4, width: 2 }, objectName: "timeline" });
  steps.forEach(([k, d], i) => {
    const x = 0.75 + i * 2.45;
    s.addShape(pres.shapes.OVAL, { x: x + 0.7, y: 2.9, w: 0.6, h: 0.6, fill: { color: i < 3 ? C.accent2 : C.accent1 }, line: { color: C.background1 }, objectName: `milestone ${i + 1}` });
    text(s, k, { x, y: 2.1, w: 2.0, h: 0.6, fontSize: 20, bold: true, color: C.text1, align: "center", fontFace: THEME.headFontFace });
    text(s, d, { x, y: 3.8, w: 2.0, h: 1.6, fontSize: 15, align: "center" });
  });
  text(s, "Amber: required before hosted use · Teal: product improvements", { x: 0.6, y: 6.2, w: 12.1, h: 0.4, fontSize: 13, color: C.accent4 });
}

// 19 — Conclusion
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Outlook" });
  s.addText("Conclusion", { placeholder: "title" });
  s.addText([
    { text: "Trustworthy AI work is mostly platform engineering", options: { breakLine: true } },
    { text: "Verification, isolation, durable state and honest accounting, delivered and tested for single-host use; hosting hardening is clearly scoped next." },
  ], { placeholder: "body" });
  s.addNotes("The main lesson: the model is a component, not the system. AgentFlow shows that durable state, explicit lifecycle rules, verification the agent cannot bypass, isolation and honest numbers are what make AI output usable. It is complete for single-host use; hosting hardening is the clearly scoped next step.");
  n += 1;
}

// 20 — Q&A
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Outlook" });
  s.addText("Questions", { placeholder: "title" });
  s.addText("github.com/CodeWithShivram/AgentFlow · docs in submission/ · 83 ADRs in docs/ADR", { placeholder: "body" });
  s.addNotes("Good discussion starters: how agents are prevented from claiming success, what happens when a worker crashes, how tenant isolation survives an application bug, and how this would be deployed for real users.");
  n += 1;
}

pres.writeFile({ fileName: OUT }).then(async () => {
  await applyTheme(OUT, THEME);
  console.log(`wrote ${OUT} (${n} slides)`);
});
