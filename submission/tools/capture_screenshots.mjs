// Captures real screenshots of the running AgentFlow UI with a demo account (headless Edge).
import puppeteer from "puppeteer-core";
import { randomBytes } from "node:crypto";

const OUT = process.argv[2];
const WEB = "http://localhost:3000";
const API = "http://localhost:8010/api/v1";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const email = `portfolio-demo-${Date.now()}@example.com`;
const password = randomBytes(18).toString("base64url") + "Aa1!";

const browser = await puppeteer.launch({
  executablePath: EDGE,
  headless: true,
  args: ["--no-sandbox", "--disable-gpu"],
  defaultViewport: { width: 1440, height: 900, deviceScaleFactor: 1 },
});
const page = await browser.newPage();
const shot = async (name, path, wait = 2500) => {
  await page.goto(`${WEB}${path}`, { waitUntil: "networkidle0", timeout: 60000 });
  await new Promise((r) => setTimeout(r, wait));
  // Hide the Next.js development overlay (not part of the application).
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await page.screenshot({ path: `${OUT}/${name}.png` });
  console.log("captured", name, page.url());
};

await shot("01-sign-in", "/login");

// Register through the API from the web origin, so the cookies are set as in normal use.
await page.goto(`${WEB}/login`, { waitUntil: "networkidle0" });
const registered = await page.evaluate(
  async (api, email, password) => {
    const r = await fetch(`${api}/auth/register`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, workspace_name: "Portfolio demo" }),
    });
    return r.status;
  },
  API, email, password,
);
console.log("register", registered);
const login = await page.evaluate(
  async (api, email, password) => {
    const r = await fetch(`${api}/auth/login`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    return r.status;
  },
  API, email, password,
);
console.log("login", login);

const workspace = await page.evaluate(async (api) => {
  const r = await fetch(`${api}/workspaces`, { credentials: "include" });
  const body = await r.json();
  return body.items[0].id;
}, API);

// A real project, created but not started (no model calls).
const project = await page.evaluate(async (api, ws) => {
  const csrf = document.cookie.split("; ").find((c) => c.startsWith("agentflow_csrf="))?.split("=")[1];
  const r = await fetch(`${api}/workspaces/${ws}/workflows`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": decodeURIComponent(csrf ?? "") },
    body: JSON.stringify({
      prompt: "Build a React tip calculator. People enter the bill, pick a tip percentage and the number of people, and see the tip, the total and the amount per person.",
      kind: "SOFTWARE_PROJECT",
    }),
  });
  return (await r.json()).id;
}, API, workspace);
console.log("project", project);

await shot("02-dashboard", `/w/${workspace}/dashboard`);
await shot("03-projects", `/w/${workspace}/projects`);
await shot("04-new-project", `/w/${workspace}/projects/new`);
await shot("05-project-page", `/w/${workspace}/projects/${project}`);
await shot("06-agents", `/w/${workspace}/agents`);
await shot("07-settings-model-providers", `/w/${workspace}/settings`);
await shot("08-analytics", `/w/${workspace}/analytics`);
await shot("09-workflows", `/w/${workspace}/workflows`);
await browser.close();
console.log("demo account:", email, "(password not stored)");
