# ADR-0083: Models per job, and a build-quality panel

- Status: Accepted
- Date: 2026-11-29
- Implements: Step 9.39
- Extends: ADR-0082 (workspace model keys), ADR-0043 (metrics rules)

## Context
- **One model for every call.** Planning, building, fixing and reviewing all used the same model. A stronger model is worth paying for in planning and fix rounds, and a cheaper one usually does for routine agent work.
- **No measure of whether changes help.** There was no number for whether a change (rules, models, checks) made builds pass more often. The gate runs that answer it were already stored.

## Decision
- **Jobs** (`app/llm/keys.py`: planning, building, fixing, reviewing) travel as the request's `profile`:
  - analysis and plan generation say `planning`;
  - semantic evaluation says `reviewing`;
  - agent calls say `building`, or `fixing` when the contract carries integration feedback (a fix round);
  - an agent configuration that names its own profile keeps it.
  - Unknown profiles are still refused.
- **The platform key:** `MODEL_JOB_MODELS` (JSON, e.g. `{"planning": "gemini/gemini-3.5-pro"}`) picks a model per job; other jobs use MODEL_NAME. They share MODEL_API_KEY, so settings refuse job models of another provider. Use workspace keys for other providers.
- **Workspace keys:**
  - Each key may be "used for" one job (`model_credentials.job`, migration 0045; NULL = all jobs).
  - A call tries the keys used for its job first, then the all-jobs keys, each in the workspace's order. Keys for other jobs never serve it.
  - A job that no enabled key covers uses the platform's key: a workspace can override only planning, for example.
  - The Model providers page has a "Used for" choice on every key and in the add form.
- **Build quality** (`app/services/build_quality.py`, `GET …/analytics/builds?days=30`, VIEWER):
  - **Source:** decided gate runs (PASSED or FAILED; NOT_RUN and re-checks ignored) of non-deleted software projects.
  - **When a project counts:** in the period of its first decided run.
  - **Per stack and overall:** passed the first time, passed in the end (each a rate with numerator and denominator, null when nothing was measured), and the average fix rounds of the projects that passed (FAILED runs before the first PASSED).
  - The Projects page shows it as a "Build quality, last 30 days" card, with a per-stack table when there is more than one stack.

## Consequences
- **Quality and cost can be tuned per job,** on the platform key or per workspace, without code changes.
- **The panel shows the effect** of such changes (and of rules like ADR-0080/0081) in real first-time pass rates.
- **Usage rows still record the model and key per call.** Which job a call belonged to is not stored separately: purposes identify planning and reviewing, but building and fixing share the agents' purposes.
