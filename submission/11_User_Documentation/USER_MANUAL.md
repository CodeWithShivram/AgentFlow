# AgentFlow — User Manual

*For people who use AgentFlow in a browser. Screenshots were captured from a running instance on 2026-11-29 (demo workspace; the generated-app screenshots come from a real project built by AgentFlow).*

## 1. Signing in

Open AgentFlow (locally: http://localhost:3000) and sign in, or create an account. Creating an account also creates your first workspace, and you are its owner.

![Sign in](screenshots/01-sign-in.png)

## 2. Finding your way around

The left sidebar has two groups:
- **Orchestration:** Dashboard, Projects, Workflows, Requests, Agents, Agent proposals, Analytics, Activity.
- **Workspace:** Members, Settings.

The bell shows notifications; the moon toggles dark mode.

![Dashboard](screenshots/02-dashboard.png)

Your role decides what you can do:

| Role | Can |
|---|---|
| Viewer | See everything in the workspace, download packages |
| Member | Also create and run projects, answer questions, start previews, request changes |
| Admin | Also approve plans, manage agents, members and model keys, delete projects |
| Owner | Also decide on actions by agents that use high-risk tools |

## 3. Building a software project

### 3.1 Describe it
Go to **Projects → New project**. Describe what you want in plain language: what it does, what people see, and what data it shows. Advanced settings (budget, deadline, parallel tasks, approval policy) are optional.

![New project](screenshots/04-new-project.png)

Good prompts name the features and the screens. For example: *"Build a React tip calculator. People enter the bill, pick 10%, 15%, 20% or a custom tip and the number of people, and see the tip, the total and the amount per person. Add a Reset button."*

### 3.2 Let AgentFlow build it
On the project page, press **Build it for me**. AgentFlow plans the project, confirms the plan (it stops if the plan has errors), approves it if you are an admin, and starts the build. It runs on the server, so you can close the page. If you are not an admin, it waits for an admin to approve the plan.

![Project page](screenshots/05-project-page.png)

Prefer to steer? Use **Plan & controls** to answer the planner's questions, review and confirm the plan, approve it and start the build yourself.

### 3.3 Follow progress
The project page shows:
- the phase and a progress bar that counts **verified** work only;
- a time-remaining range, when there is enough history to estimate one;
- the tasks and who is working on them;
- **integration runs**: the project's checks (type checks, tests, build, browser checks) run in an isolated sandbox;
- the planned **user flows** that the browser check clicks through;
- screenshots of the finished page.

If something needs you, a **Needs attention** box says why (for example "Planning failed" or "The plan is ready to review") and links to where you can act. **Notify me when it's done** sends a browser notification.

### 3.4 When checks fail
AgentFlow automatically asks the agents who own the failing files to fix them, up to two rounds. When a check names both the code and its tests, one agent fixes both. If checks still fail, the project is **Blocked**. Resume it from Plan & controls to try again, or ask for a replan.

### 3.5 Get the result
When the checks pass, the project is **Completed** and a **Verified** ZIP appears under Deliverables, with a build report (what was checked, how to run it). Web projects also show a screenshot of the finished page:

![Generated app](screenshots/generated-tip-calculator-flow-1.png)

### 3.6 Live preview (web projects)
Press **Start live preview**, wait up to a minute, then **Open the app**. The preview:
- runs on the AgentFlow machine;
- has no internet access;
- stops by itself after 15 minutes (or press **Stop**).

### 3.7 Changing a finished project
Use **Request a change** on a completed project. AgentFlow creates a new version that starts from the verified code, plans only the change, and lists what changed. **Re-run checks** re-tests a completed project without changing it.

## 4. The Projects list
The list shows each project's status and, when it needs you, why (for example *Plan ready to review*, *Blocked*, *Stalled*). The **Build quality** card shows how often projects passed their checks the first time and how many fix rounds the rest needed.

![Projects](screenshots/03-projects.png)

## 5. Other work: workflows
**Workflows** handle general (non-software) requests, such as research, analysis and writing, with the same planning, verification and reporting. Each workflow has a task graph, a timeline and a report.

![Workflows](screenshots/09-workflows.png)

## 6. Requests and approvals
**Requests** lists the questions and approvals waiting for people. Members answer clarifications. Admins (or owners, for high-risk actions) approve or reject agents' requests, and every decision is recorded.

## 7. Agents
**Agents** lists the built-in and workspace agents with their versions and skills. Admins can create agents from the curated tool catalog and approve agent proposals.

![Agents](screenshots/06-agents.png)

## 8. Analytics
**Analytics** shows model usage, tokens and costs (by actual, estimated or mock basis, never mixed), per-agent figures, latency and failure metrics. Unpriced calls are shown as unpriced, not as zero.

![Analytics](screenshots/08-analytics.png)

## 9. Settings → Model providers (admins)
Add your own model keys (Google Gemini, Anthropic, OpenAI):
- **Add a key:** give each key a label, a model (for example `gemini/gemini-3.5-flash-lite`) and optionally **Used for** one job (Planning, Building, Fixing or Reviewing).
- **Order:** keys are tried top to bottom. A key that is rate limited or out of credit rests for a while and the next one is used.
- **Test** makes one tiny call and shows the result.
- **Privacy:** keys are encrypted and never shown again, only their last four characters.

![Model providers](screenshots/07-settings-model-providers.png)
