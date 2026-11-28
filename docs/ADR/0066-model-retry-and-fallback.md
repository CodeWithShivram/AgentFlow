# ADR-0066: Retry and fallback for transient model errors

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.20
- Amends: ADR-0013 (gateway), ADR-0020 (LiteLLM: its own retries stay off)

## Context
- **Gemini often answered 503 "high demand".** The larger models were unusable and the setup settled on `gemini-3.5-flash-lite`.
- **A single transient failure is costly.** Analysis and planning retry by themselves, but agent attempts and semantic evaluations fail on one transient error, which can escalate a task (EVALUATION_UNAVAILABLE).

## Decision
- **LiteLLM's built-in retries stay off.** `LiteLLMAdapter` (the only LiteLLM importer) classifies provider failures that may succeed later: `ServiceUnavailableError`, `RateLimitError`, `InternalServerError`, `Timeout` and `APIConnectionError`. It raises the platform's `TransientModelError` for them. Other errors, such as bad requests and authentication, are unchanged.
- **The gateway retries, then falls back.**
  - It tries the configured model, then `MODEL_TRANSIENT_RETRIES` more times (default 1, at most 3) with a backoff (2 s, 4 s, …).
  - Then it tries the optional `MODEL_FALLBACK_NAME` (a LiteLLM model string) the same way, with no wait before switching models.
  - Only `TransientModelError` is retried; when every attempt is used up, the call fails with `ModelCallFailedError` as before.
- **Every attempt is recorded,** as its own `llm_usage` row with the model actually used. Transient failures carry the error code `MODEL_UNAVAILABLE`. Costs are linked to the fallback model's price when it answers.

## Consequences
- **Short provider overloads no longer fail attempts or evaluations,** and a stronger primary model can be configured with a lighter fallback.
- **Retries multiply with the planning jobs' own attempts:** at most 3 × (2 + 2) calls, all recorded. Keep `MODEL_TRANSIENT_RETRIES` low.
- **The fallback model needs a price entry** to count toward budgets (ADR-0039); unpriced calls stay unpriced.
