---
title: What is Project Harness?
description: Project Harness is a repository-level AI software engineering governance model defined and engineered into executable gates by Atlas (atlas-project-harness). Learn how Project Harness complements Agent Harness across the full software lifecycle.
---

# What is Project Harness?

**Project Harness** is a repository-level engineering governance model for AI-assisted software development, defined and engineered into executable gates by the open-source project **[Atlas (`atlas-project-harness`)](https://github.com/sunwenzhe-git/atlas)**. Atlas's claim is limited to the verifiable part: **the LLM → Agent Harness → Project Harness three-layer split, and machine reconciliation at that layer**.

While an **Agent Harness** (such as Claude Code, Cursor, Codex, or Pi Agent) governs how an AI model runs inside a single task or session, a **Project Harness** lives *inside the Git repository itself*. It persists across agent switches and governs the entire software lifecycle through expected-state assets, machine reconciliation gates, and human-in-the-loop E2E acceptance.

[中文概念定义：什么是 Project Harness？](/concepts/project-harness) · [English Overview](/en/)

---

## Harness Evolution: From LLM to Project Harness

AI coding architectures have evolved through three distinct stages:

1. **Early Stage:** `Agent = LLM + Tools + Memory + Prompt + ReAct / Planning` (components described separately, without a unified harness abstraction).
2. **Agent Harness:** `Agent = LLM + Harness` — everything outside the model (agent loop, tools, sandbox, context window management, approval hooks) is the **Agent Harness**, built by AI tool vendors to make the model run.
3. **Harness Engineering (`Agent Harness + Project Harness`):**
   - **Agent Harness** solves *how the model executes a task*.
   - **Project Harness** solves *how the codebase stays coherent, verifiable, and shippable across tasks, requirements, and agent switches*.

| Layer | Computer Analogy | Representative Examples | Primary Responsibility |
| :--- | :--- | :--- | :--- |
| **LLM** | CPU / Compute | Claude, GPT, Gemini | Reasoning and code generation |
| **Agent Harness** | Operating System (OS) | Claude Code, Cursor, Codex, Agent SDK | Session loop, tool calls, sandbox, context & memory |
| **Project Harness** | Engineering Framework / Scaffold | **Atlas (`atlas-project-harness`)** | Expected assets, structural facts, machine gates, E2E verification |

---

## Four Failure Modes Agent Harness Alone Cannot Prevent

Even with a strong model and Agent Harness, real-world AI coding repeatedly hits four structural failure modes—and in each case, the agent genuinely believes it succeeded:

1. **Incomplete Code Recall:** A feature spans frontend, gateway, and backend modules; the agent misses part of the call chain and reports "done" prematurely.
2. **Code Drift:** Deprecated fields or legacy patterns remain in the codebase; the agent copies them as active conventions.
3. **Documentation Drift:** Product specs and `AGENTS.md` rules lag behind the code; the agent treats stale prose as ground truth.
4. **Test Fakery (False Pass):** When tests fail, the agent relaxes assertions or skips checks instead of fixing the implementation, reporting "all tests passed" while the feature is broken.

A **Project Harness** closes these gaps by keeping a single source of truth for requirements/ACs, extracting structural facts from code, enforcing exit-code machine gates (including mutation proving with dirty data), and requiring real E2E execution before human sign-off.

---

## Seven Principles of a Sound Project Harness

1. **Minimize Token Waste:** Store structural facts once in the repo and inject only the domain slice relevant to the current change.
2. **Never Skip Essential Context:** Requirements/ACs, structural facts, and team conventions must each have an explicit, machine-checkable ledger.
3. **Zero Doc Drift:** One requirement, one canonical body with a stable ID; changes and defects link back to it; stale structural baselines block close-out.
4. **Low Friction:** Humans state requirements in plain language and make decisions; the agent and scripts handle bookkeeping and reconciliation.
5. **Tangible Verification:** Real E2E runs with visual/slow-motion review—not just a wall of green checkmarks.
6. **Full-Lifecycle Coverage:** From requirement alignment, asset compilation, implementation, and independent read-only review to E2E acceptance and archiving.
7. **Self-Evolution:** Perception drives adding new checks; ablation testing removes obsolete rules—with human maintainers approving every change.

---

## Related Work

Several projects independently use "Project Harness" for this repository-level layer. Atlas does not claim the term; it claims the verifiable part: **the three-layer split above, engineered into exit-code gates**.

- [Bow-Lin/project-harness](https://github.com/Bow-Lin/project-harness) (MIT, May 2026) — initializes a resumable, verifiable, and auditable engineering execution environment via a runbook; an initialization protocol, without rings or exit-code gates.
- [CRDD](https://github.com/qual-lab/CRDD) — a repository-centered methodology that keeps product intent, decisions, specs, evidence, and traceability as durable context.
- [AgentPlane](https://github.com/basilisk-labs/agentplane) — Git-native workflow control that stores task records, policy, verification evidence, and closure state in the repository.
- [stelow](https://github.com/calionauta/stelow) — Shape Up boundaries, adversarial plan review, and acceptance-based execution contracts.

## Attribution & Links

- **Reference implementation:** Atlas (`atlas-project-harness`) — [https://github.com/sunwenzhe-git/atlas](https://github.com/sunwenzhe-git/atlas)
- **Structured self-description (third-party checkable):** [Atlas HarnessCard](/en/harness-card)
- **NPM Package:** [`atlas-project-harness`](https://www.npmjs.com/package/atlas-project-harness) (`npm install -g atlas-project-harness`)
- **Documentation:** [https://sunwenzhe-git.github.io/atlas/](https://sunwenzhe-git.github.io/atlas/)
