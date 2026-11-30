// Builds the submission PDFs: Markdown -> HTML (marked) -> PDF (headless Edge via puppeteer-core).
// Usage: node build_pdfs.mjs <repo root>
import { marked } from "marked";
import puppeteer from "puppeteer-core";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const ROOT = path.resolve(process.argv[2]);
const SUB = path.join(ROOT, "submission");
const OUT = path.join(ROOT, "dist", "pdf");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const VERSION = "1.0";
const DATE = "2026-11-29";
const COMMIT = "2846b4e";
fs.mkdirSync(OUT, { recursive: true });

const sub = (...p) => path.join(SUB, ...p);
const DIAGRAMS = sub("03_System_Architecture", "diagrams");

function diagramsMarkdown() {
  const readme = fs.readFileSync(path.join(DIAGRAMS, "README.md"), "utf8");
  const rows = [...readme.matchAll(/^\| (\d+) \| `([^`]+)\.mmd` \| ([^|]+) \| ([^|]+) \|$/gm)];
  let md = readme.replace(/^# .*\n/, "") + "\n\n## Diagram gallery\n\n";
  for (const [, num, name, title, what] of rows) {
    md += `### ${num}. ${title.trim()}\n\n${what.trim()}\n\n![${title.trim()}](png/${name}.png)\n\n`;
  }
  return { md, dir: DIAGRAMS };
}

const DOCS = [
  ["Project_Overview", "Project Overview", [
    sub("01_Project_Overview", "PROJECT_OVERVIEW.md"), sub("01_Project_Overview", "ABSTRACT.md"),
    sub("01_Project_Overview", "PROBLEM_STATEMENT.md"), sub("01_Project_Overview", "OBJECTIVES.md"),
    sub("01_Project_Overview", "FEATURES.md"), sub("01_Project_Overview", "SCOPE_AND_LIMITATIONS.md"),
    sub("01_Project_Overview", "FUTURE_ENHANCEMENTS.md"), sub("00_Project_Discovery", "PROJECT_DISCOVERY.md"),
  ]],
  ["Software_Requirements_Specification", "Software Requirements Specification", [sub("02_Requirements", "SRS.md")]],
  ["High_Level_Design", "High-Level Design", [sub("03_System_Architecture", "HLD.md")]],
  ["Low_Level_Design", "Low-Level Design", [sub("04_Technical_Design", "LLD.md")]],
  ["System_Architecture", "System Architecture Diagrams", ["@diagrams"]],
  ["API_Documentation", "API Documentation", [sub("05_API_Documentation", "API_DOCUMENTATION.md")]],
  ["Database_Design", "Database Design", [sub("06_Database_Design", "DATABASE_DESIGN.md")]],
  ["Testing_Report", "Testing and Quality Report", [
    sub("08_Testing_And_Quality", "TEST_EXECUTION_REPORT.md"), sub("08_Testing_And_Quality", "TEST_STRATEGY.md"),
    sub("08_Testing_And_Quality", "TEST_PLAN.md"), sub("08_Testing_And_Quality", "TEST_CASES.md"),
    sub("08_Testing_And_Quality", "QUALITY_ASSESSMENT.md"), sub("08_Testing_And_Quality", "KNOWN_ISSUES.md"),
  ]],
  ["Security_Assessment", "Security Assessment", [sub("09_Security", "SECURITY_ASSESSMENT.md")]],
  ["Developer_Guide", "Developer Guide", [
    sub("07_Implementation_Guide", "DEVELOPER_GUIDE.md"),
    sub("10_Deployment_And_DevOps", "DEPLOYMENT_GUIDE.md"), sub("10_Deployment_And_DevOps", "CI_CD_DOCUMENTATION.md"),
    sub("10_Deployment_And_DevOps", "INFRASTRUCTURE.md"), sub("10_Deployment_And_DevOps", "MONITORING_AND_LOGGING.md"),
    sub("10_Deployment_And_DevOps", "BACKUP_AND_RECOVERY.md"), path.join(ROOT, "CONTRIBUTING.md"),
  ]],
  ["User_Manual", "User Manual", [
    sub("11_User_Documentation", "USER_MANUAL.md"), sub("11_User_Documentation", "INSTALLATION_GUIDE.md"),
    sub("11_User_Documentation", "QUICK_START.md"), sub("11_User_Documentation", "FAQ.md"),
    sub("11_User_Documentation", "TROUBLESHOOTING.md"),
  ]],
  ["Final_Project_Report", "Final Project Report", [sub("14_Final_Reports", "FINAL_PROJECT_REPORT.md")]],
  ["Interview_Guide", "Interview Guide", [sub("13_Portfolio_Assets", "INTERVIEW_GUIDE.md")]],
];
// Optional: build only the named documents (argv[3], comma-separated).
const ONLY = process.argv[3] ? new Set(process.argv[3].split(",")) : null;

const slug = (text) => text.toLowerCase().replace(/<[^>]+>/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

function render(md, dir, part) {
  // Images: absolute file URLs, so pages from several folders can be combined.
  md = md.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (all, alt, src) =>
    /^https?:/.test(src) ? all : `![${alt}](${pathToFileURL(path.resolve(dir, src)).href})`);
  // Links to other Markdown files are kept as text (the PDF is self-contained).
  md = md.replace(/(?<!!)\[([^\]]+)\]\((?!https?:|#)[^)]+\)/g, "$1");
  const toc = [];
  const renderer = new marked.Renderer();
  renderer.heading = ({ tokens, depth }) => {
    const text = marked.Parser.parseInline(tokens);
    const id = `p${part}-${slug(text)}`;
    if (depth <= 3) toc.push({ depth, text, id });
    return `<h${depth} id="${id}">${text}</h${depth}>`;
  };
  const html = marked.parse(md, { renderer, gfm: true });
  return { html, toc };
}

const CSS = `
@page { size: A4; margin: 22mm 16mm 20mm 16mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10.3pt; line-height: 1.5; color: #1f2933; }
h1, h2, h3, h4 { color: #0b3a6f; line-height: 1.25; page-break-after: avoid; break-after: avoid; }
h1 { font-size: 21pt; border-bottom: 3px solid #3367d6; padding-bottom: 6px; margin-top: 0; page-break-before: always; break-before: page; }
h2 { font-size: 15pt; margin-top: 22px; border-bottom: 1px solid #d0d7de; padding-bottom: 3px; }
h3 { font-size: 12pt; margin-top: 16px; }
h4 { font-size: 10.5pt; margin-top: 12px; color: #334e68; }
p, li { orphans: 3; widows: 3; }
a { color: #1a56c4; text-decoration: none; }
code { font-family: Consolas, "Cascadia Mono", monospace; font-size: 8.8pt; background: #f2f4f7; padding: 1px 4px; border-radius: 3px; }
pre { background: #f6f8fa; border: 1px solid #d0d7de; border-radius: 6px; padding: 9px 11px; white-space: pre-wrap; word-break: break-word; page-break-inside: avoid; }
pre code { background: none; padding: 0; font-size: 8.4pt; }
table { border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 8.8pt; page-break-inside: auto; }
thead { display: table-header-group; }
tr { page-break-inside: avoid; break-inside: avoid; }
th { background: #e8f0fe; color: #0b3a6f; text-align: left; }
th, td { border: 1px solid #cfd8e3; padding: 4px 6px; vertical-align: top; word-break: break-word; }
tr:nth-child(even) td { background: #fafbfc; }
img { display: block; max-width: 100%; max-height: 228mm; object-fit: contain; margin: 10px auto; page-break-inside: avoid; border: 1px solid #e4e7eb; }
blockquote { border-left: 4px solid #3367d6; margin: 8px 0; padding: 4px 12px; color: #52606d; background: #f5f8ff; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; page-break-after: always; }
.cover .brand { font-size: 13pt; letter-spacing: 4px; color: #3367d6; text-transform: uppercase; font-weight: 600; }
.cover .title { font-size: 32pt; font-weight: 700; color: #0b3a6f; margin: 14px 0 8px; line-height: 1.15; }
.cover .subtitle { font-size: 13pt; color: #52606d; max-width: 150mm; }
.cover .meta { margin-top: 40px; font-size: 10pt; color: #334e68; border-top: 2px solid #3367d6; padding-top: 12px; }
.cover .meta div { margin: 3px 0; }
.toc { page-break-after: always; }
.toc h2 { border: none; font-size: 17pt; }
.toc ol { list-style: none; padding-left: 0; margin: 0; }
.toc li { margin: 3px 0; }
.toc .d1 { font-weight: 600; margin-top: 9px; }
.toc .d2 { padding-left: 14px; }
.toc .d3 { padding-left: 30px; font-size: 9.2pt; color: #52606d; }
`;

const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox", "--disable-gpu", "--allow-file-access-from-files"] });
const results = [];
for (const [file, title, sources] of DOCS) {
  if (ONLY && !ONLY.has(file)) continue;
  let body = "";
  const toc = [];
  sources.forEach((source, index) => {
    const { md, dir } = source === "@diagrams"
      ? diagramsMarkdown()
      : { md: fs.readFileSync(source, "utf8"), dir: path.dirname(source) };
    let text = md;
    if (!/^# /m.test(text.split("\n").slice(0, 3).join("\n"))) text = `# ${title}\n\n${text}`;
    const part = render(text, dir, index);
    body += part.html;
    toc.push(...part.toc);
  });
  const tocHtml = `<section class="toc"><h2>Contents</h2><ol>${toc
    .filter((t) => t.depth <= (toc.length > 120 ? 2 : 3))
    .map((t) => `<li class="d${t.depth}"><a href="#${t.id}">${t.text}</a></li>`).join("")}</ol></section>`;
  const cover = `<section class="cover"><div class="brand">AgentFlow</div><div class="title">${title}</div>
    <div class="subtitle">Multi-agent AI orchestration platform: from one prompt to planned, verified, sandbox-tested software.</div>
    <div class="meta"><div><b>Document version:</b> ${VERSION}</div><div><b>Generated:</b> ${DATE}</div>
    <div><b>Source:</b> github.com/CodeWithShivram/AgentFlow, commit ${COMMIT}</div>
    <div><b>Status:</b> Describes the implementation as built; no unimplemented feature is presented as implemented.</div></div></section>`;
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>AgentFlow — ${title}</title><style>${CSS}</style></head><body>${cover}${tocHtml}${body}</body></html>`;
  const htmlPath = path.join(OUT, `.${file}.html`);
  fs.writeFileSync(htmlPath, html, "utf8");
  const page = await browser.newPage();
  await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "networkidle0", timeout: 120000 });
  const broken = await page.evaluate(() => [...document.images].filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.src));
  const pdfPath = path.join(OUT, `${file}.pdf`);
  await page.pdf({
    path: pdfPath,
    format: "A4",
    printBackground: true,
    displayHeaderFooter: true,
    margin: { top: "22mm", bottom: "20mm", left: "16mm", right: "16mm" },
    headerTemplate: `<div style="font-size:7.5pt;color:#7b8794;width:100%;padding:0 16mm;display:flex;justify-content:space-between;font-family:Segoe UI,Arial"><span>AgentFlow</span><span>${title}</span></div>`,
    footerTemplate: `<div style="font-size:7.5pt;color:#7b8794;width:100%;padding:0 16mm;display:flex;justify-content:space-between;font-family:Segoe UI,Arial"><span>v${VERSION} · ${DATE}</span><span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>`,
  });
  await page.close();
  fs.unlinkSync(htmlPath);
  results.push({ file: `${file}.pdf`, images: (body.match(/<img /g) || []).length, broken: broken.length, bytes: fs.statSync(pdfPath).size });
  console.log(`${file}.pdf  images=${results.at(-1).images} broken=${broken.length} size=${Math.round(results.at(-1).bytes / 1024)}KB`);
}
await browser.close();
fs.writeFileSync(path.join(OUT, "pdf-build-report.json"), JSON.stringify(results, null, 2));
