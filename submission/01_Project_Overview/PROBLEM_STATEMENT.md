# Problem Statement

## The problem

AI models can produce code and text quickly, but a single model call is not a dependable way to finish real work:

1. **No structure.** Larger requests need decomposition, dependencies and parallel work. One long prompt loses track.
2. **No verification.** Models confidently report success. Without independent checks, broken code and unmet requirements go unnoticed.
3. **No safety boundary.** Running model-generated code on a developer's machine or server is risky: it can reach the network, the file system or secrets.
4. **No oversight or accountability.** Teams need approvals, roles, audit trails and the ability to pause, retry or reassign work.
5. **No cost control.** Model usage costs money. Teams need per-call records, budgets and reports they can trust.
6. **Fragile provider access.** A single API key that hits a rate limit or runs out of credit stops all work.

## Why it matters

The gap between "the model wrote something" and "this is finished, tested and safe to use" is where most of the effort and risk sit. Closing it lets small teams get real prototypes from AI agents without blind trust.

## Who is affected

- Developers and small teams building prototypes and internal tools.
- Technical leads who must control quality and spend.
- Operators who must keep data and keys under their control.

## Scope addressed by AgentFlow

Planning and executing multi-step AI work with verification, human control, isolation of generated code, and transparent usage and cost, with a focus on generating small, tested software projects.
