# Quick Start

Assumes AgentFlow is installed (see `INSTALLATION_GUIDE.md`).

1. **Start:** `powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 up`, then open http://localhost:3000.
2. **Sign up.** Your first workspace is created for you, with you as owner.
3. **(Optional)** In **Settings → Model providers**, add a model key and press **Test**.
4. **Projects → New project**, and paste a prompt, for example:
   > Build a React tip calculator. People enter the bill, pick 10%, 15%, 20% or a custom tip and the number of people, and see the tip, the total and the amount per person. Add a Reset button.
5. On the project page, press **Build it for me**. You can close the page.
6. When the project shows **Completed** (usually a few minutes with a fast model), download the **Verified** ZIP under Deliverables, or press **Start live preview** to try it.
7. To run the ZIP, follow the "Run it" section of its build report. For a React site: `npm install`, then `npm run dev`.

**Stop AgentFlow:** `scripts/dev.ps1 down`.
