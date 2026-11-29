# ADR-0082: Workspace model keys with ordered failover

- Status: Accepted
- Date: 2026-11-29
- Implements: Step 9.38
- Extends: ADR-0013 (model gateway), ADR-0020 (LiteLLM), ADR-0066 (retry and fallback), ADR-0040 (costs)

## Context
- **One key for the whole platform.** Every model call used the single MODEL_API_KEY from `.env`. Workspaces could not bring their own keys, spread load over several keys, or keep working when one key ran out of credit.
- **Bug: the fallback used the wrong key.** MODEL_FALLBACK_NAME was called with the same MODEL_API_KEY, so a fallback to another provider's model sent the wrong provider's key.
- **Bug: the wrong provider was recorded.** Usage rows recorded the main model's provider even when the fallback served the call, so the price lookup (by provider and model) could miss.

## Decision
- **Storage:** `model_credentials` (migration 0044, row-level security; worker SELECT and UPDATE).
  - **Columns:** provider (gemini, anthropic, openai), label, LiteLLM model (`<provider>/<model>`), position, enabled, the encrypted key, a hint (last four characters), rest state (`cooldown_until`, `last_error_code`), `last_used_at` and the last test result.
  - **Delete** wipes the ciphertext and keeps the row (`deleted_at`), so `llm_usage.credential_id` (new) still names the key.
- **Encryption** (`app/llm/keys.py`, new dependency `cryptography`):
  - AES-256-GCM under `MODEL_KEYS_MASTER_KEY` (32 bytes, URL-safe base64, in `.env`, redacted from logs).
  - A fresh nonce per write. Associated data binds each value to its workspace, row and provider, so a copied value does not decrypt.
  - Without a master key the API answers `KEY_STORAGE_UNAVAILABLE` and every call uses MODEL_API_KEY as before.
- **Who sees what:**
  - The API only encrypts. Workers decrypt per call; plaintext lives only in memory for that call.
  - Responses carry the hint, never the key. Validation errors never echo submitted values (existing handler).
- **API** (`/workspaces/{id}/model-keys`, ADMIN only): list, add, rename / change model / enable / replace key (`PATCH`), order (`POST …/order`, every key once), test (`POST …/{id}/test`), delete. Replacing a key clears its rest and test result.
- **Failover** (`ModelGateway`, `KeyStore`, `DatabaseKeyStore`):
  - **Which keys:** a workspace with any enabled key uses only its keys, in order, never the platform key. Resting keys are skipped.
  - **Rate limited** (`KEY_RATE_LIMITED`): the key rests for the provider's Retry-After, capped at 15 min, else 1 min. The next key is tried.
  - **Out of credit or quota** (`KEY_QUOTA_EXHAUSTED`): OpenAI `insufficient_quota`, Anthropic's credit 400, Gemini quota and 402. The key rests 1 h.
  - **Key rejected** (`KEY_INVALID`: 401/403, or a value that does not decrypt) and **model not available** (`MODEL_NOT_FOUND`): the key rests 24 h.
  - **Provider overloaded** (`MODEL_UNAVAILABLE`: 503, 500, timeout, connection): the same key is retried first (MODEL_TRANSIENT_RETRIES), then the next key. No rest.
  - **Errors that would fail with any key** (malformed request, context too long, content policy): the call fails at once, with no failover.
  - **All keys resting or disabled:** the call fails ("every workspace model key is resting or disabled").
  - A successful call clears the key's rest and error.
- **Tracking:**
  - Every attempt writes its own usage row with `credential_id` and the provider of the key or model that made it, so costs are priced by the right provider.
  - The platform path now names the fallback model's own provider.
- **Key test:** `POST …/test` writes a `model_key.test` outbox row. The worker makes one tiny recorded call with that key only (purpose `credential_test`, a platform purpose) and stores OK, or FAILED with the code. A test never rests the key.
- **UI:** Settings → **Model providers** (admins). The ordered list shows label, provider, model and hint, rest and test badges, and last use. Actions: move up and down, enable switch, Test, Replace key (password field), Delete with confirmation. The add form takes provider, label, model and key; the key field clears after saving.

## Consequences
- **Workspaces can bring several keys** across providers and keep working when one is limited or out of credit. Usage and cost reports say which key and provider served each call.
- **The master key must stay stable.** Losing or changing it makes stored keys unreadable: they rest as KEY_INVALID and must be re-entered. Rotation (re-encrypting under a new master key) is not implemented; values carry a `v1:` version for it.
- **MODEL_API_BASE applies only to the platform key**, not to workspace keys.
- **Not done:** per-key spending limits and per-key analytics views (the data is recorded).
