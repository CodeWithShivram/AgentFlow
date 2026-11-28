# ADR-0073: Search, duplicate and notifications for projects

- Status: Accepted
- Date: 2026-11-28
- Implements: Steps 9.28 and 9.29

## Context
- **The Projects list only paged.** Finding a project took scrolling.
- **Variations meant retyping.** Building a variation of a project meant copying its prompt by hand.
- **People watched builds.** Builds take minutes, and people kept the tab in view to see them finish.

## Decision
- **Search and status filter (9.28).**
  - The workflow list takes `q`: words in the prompt or the project spec's name, matched case-insensitively. The input is limited to 200 characters, and `%`, `_` and `\` are matched literally. The status filter already existed.
  - The Projects list shows a search box (debounced) and a status selector. Both live in the URL, so they survive reloads and can be shared, and any change returns to page 1. A filtered empty list says "No matching projects".
- **Duplicate (9.28).** **Duplicate** on a project page (members) opens New project with `?from=<id>`, and the form starts from that project's prompt. Nothing else is copied. The new project is planned from scratch, unlike a change request (ADR-0059).
- **Notifications (9.29).**
  - **Notify me when it's done** asks the browser's permission.
  - While a project page is open in the background and permission is granted, the page notifies once when the project enters COMPLETED, FAILED or NEEDS_ATTENTION.
  - It uses the browser Notification API only: no service, push server or stored subscription.

## Consequences
- **Everyday use is faster,** with no new backend service. The only backend change is the list's `q` parameter.
- **Notifications need the page open.** Real push notifications (closed page, email, chat) would need a service and a new ADR.
