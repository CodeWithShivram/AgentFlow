# ADR-0069: What a change project changed

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.24
- Amends: ADR-0059 (change projects), ADR-0052 (packages and build report)

## Context
- **A change project's package contains the whole project,** not only what changed. People reviewing a new version want the list of files it added, changed or removed.

## Decision
- **The seed commit is the reference.** A change project's repository starts with one platform commit holding the base's files (`changes.SEED_MESSAGE`, "Start from the verified project at …"). `ProjectWorkspaces.changes_since_seed` finds that commit by its message and lists `git diff --name-status --no-renames` from it to HEAD as added, changed and removed. Renames count as a removal and an addition. This works even after the base project was deleted.
- **Stored with the package:** `project_packages.changes` (JSONB, migration 0040), set when a change project is packaged; NULL for other projects. A Git error leaves it NULL rather than failing the package.
- **Shown in three places:** the build report's "Changes from the previous version" section, the package API, and Deliverables ("Changes from the previous version: 1 added, 2 changed, 0 removed", expandable).

## Consequences
- **Each version says what it changed,** next to its download.
- **File names only.** Content diffs stay in the ZIPs, or in Git for the platform.
