# ADR-0074: A screenshot after each user flow

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.30
- Amends: ADR-0057 (UI preview), ADR-0062 (flows)

## Context
- **The preview showed only the first page.** Features behind clicks never appeared in it. The checkout change's screenshot looked identical to the base, because the Checkout button only shows with items in the cart.

## Decision
- **The browser check saves one screenshot per flow.** `ui_smoke.py` saves the page at the end of each planned flow, or where it stopped, as `.agentflow/flow-<n>.png`, whether the flow passed or failed. A missing picture never changes the result.
- **The integration job collects them** with the main preview, through `collect`, and stores each as a `UI_PREVIEW` artifact (`ui-flow-<n>-<sha>.png`). It links them from the browser check as `flow_preview_artifact_ids`, by flow position, with `null` where a flow left no picture. Storage errors drop only the picture.
- **The project page shows them** under the UI preview as a strip captioned "After: <flow name>".

## Consequences
- **People see the result of each journey,** such as the order confirmation after checkout, not just the start page.
- **About 10–60 KB per flow,** at most 3 flows per run.
- **Found while building it:** the step loop's variable reused the flow number's name, so the first version saved `flow-3.png` for a three-step flow. A sandbox test now checks the stored picture is `ui-flow-1-…`.
