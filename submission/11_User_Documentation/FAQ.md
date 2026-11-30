# FAQ

**Do I need an AI model key?**
No. Without one, AgentFlow uses a deterministic mock model (good for trying the workflow; the results are placeholders). For real results, set `MODEL_API_KEY` in `.env` or add keys under Settings → Model providers.

**Which models work?**
Any model LiteLLM can route. Workspace keys support Google Gemini, Anthropic and OpenAI.

**Is the generated code safe to run?**
AgentFlow runs it only in isolated Docker containers: no network, a read-only system, a non-root user, and CPU and memory limits. When you download and run a ZIP yourself, treat it like any code from the internet and review it first.

**What does "Verified" mean on a package?**
The exact commit in the ZIP passed all of the stack's checks in the sandbox. "Partial" means an admin packaged a project whose checks had not passed.

**Why is my project "Blocked"?**
Its checks still failed after the automatic fix rounds. Open the project, read the failing check under Integration, then resume it from Plan & controls, or request a replan.

**What does "Stalled" mean?**
Nothing has happened for over 15 minutes and no work is queued. Usually the worker is not running: check `scripts/dev.ps1 status`.

**Can other people open my live preview?**
No. Previews listen on 127.0.0.1 of the AgentFlow machine only, and stop after 15 minutes.

**Are my model keys visible to other admins?**
No. Keys are encrypted at rest and never returned by the API. Admins see only the last four characters.

**Why do costs show as "unpriced"?**
AgentFlow never guesses prices. An operator must load the provider's prices (`app/llm/pricing.json`, `python -m app.llm.pricing load`).

**Is AgentFlow open source?**
The repository currently has no license file, so all rights are reserved by default.
