---
title: Atlas HarnessCard
description: A structured, third-party-checkable description of the Atlas harness layer (control, agency, runtime), based on the CAR decomposition from "Harness Engineering for Language Agents" (preprints 202603.1756).
---

# Atlas HarnessCard

A HarnessCard is a lightweight reporting artifact for the harness layer around a language model. This page is a **HarnessCard-style** self-description of Atlas, organized by the control–agency–runtime (CAR) decomposition proposed in [Harness Engineering for Language Agents: The Harness Layer as Control, Agency, and Runtime](https://www.preprints.org/manuscript/202603.1756) (preprints 202603.1756, v2). It follows that structure; it does not claim field-by-field compliance with the paper's Appendix B template.

| Field | Value |
| --- | --- |
| System | Atlas (`atlas-project-harness`) |
| Version | See `package.json` (`atlas --version`) |
| Repository | <https://github.com/sunwenzhe-git/atlas> |
| Package | <https://www.npmjs.com/package/atlas-project-harness> |
| License | Apache-2.0 (code) |
| Layer | Project Harness — repository-level, above the Agent Harness |
| Card date | 2026-12-04 |

## 1. One-sentence definition

**Project Harness** is a repository-level engineering governance layer: it keeps the intended state of a project as first-class assets inside Git, and reconciles those assets against the actual codebase with deterministic machine gates, so that "done" is a verifiable verdict rather than an agent's self-report.

Atlas is not an agent runtime and does not call a model. It sits alongside whichever Agent Harness (Claude Code, Codex, Cursor, Pi Agent) is driving the session.

## 2. Control — who decides whether to continue or stop

| Question | Atlas's answer |
| --- | --- |
| Who owns the completion verdict? | Machines. `atlas check` emits one line per gate (`ok` / `FAIL` / `WARN` / `SKIP` / `N/A`). `FAIL` is the only state that sets exit code 1. |
| Can the acting agent talk its way out? | No. A gate cannot be argued with; it returns a verdict and an exit code. |
| What does "not yet reached" look like? | `SKIP` is a distinct state from `FAIL`, so "the step has not run" and "the step failed" are never conflated. |
| Where does human judgement enter? | Final acceptance. End-to-end cases are run and observed by a human; the machine proves conformance, not product intent. |

## 3. Agency — who is allowed to act

| Question | Atlas's answer |
| --- | --- |
| Who writes the code? | The Agent Harness. Atlas does not generate application code. |
| What does Atlas do to the repository? | Reads it, reconciles it, and writes governance assets (product facts, structural facts, acceptance cases, seals). |
| How many orchestration entry points are there? | One. `apply` compiles a requirement, or an existing codebase, into the project-level expected assets before implementation starts. |
| What is the unit of accountability? | A task bound to the upstream assets it was accepted against, recorded as a seal with history-safe semantics. |

## 4. Runtime — where the state lives

| Question | Atlas's answer |
| --- | --- |
| Where do contracts live? | In the Git repository, not in a session, a vendor cloud, or a chat transcript. |
| What survives an agent switch? | Everything that matters: expected assets, structural facts, acceptance cases, and seals. |
| How are the assets organized? | Three rings — a structure baseline (what exists), project-level product facts with acceptance criteria (what should be true), and acceptance cases (how "true" is proven). |
| How is the harness installed and refreshed? | `atlas init` assembles it; `atlas update` refreshes assembled assets without overwriting business configuration; `atlas upgrade` upgrades the CLI itself. |

## 5. Evidence — how to check these claims without trusting this page

```bash
git clone https://github.com/sunwenzhe-git/atlas && cd atlas
npm install -g atlas-project-harness
atlas --version          # must match package.json
atlas check --fast       # gate lines + non-zero exit on FAIL
```

- Gate semantics and exit-code discipline: [Gates overview](/gates/iron-gates)
- Asset model: [Three-ring asset system](/concepts/rings)
- Single orchestration entry: [Apply](/concepts/apply)
- Concept definition: [What is Project Harness?](/en/project-harness)

## 6. What this card does not claim

- **Not a harness under the HARNESS-DB screening definition.** Atlas does not assemble model input, execute model-chosen actions, or own the agent loop; those are Agent Harness responsibilities.
- **Not a model-quality claim.** Atlas changes what counts as completion, not what the model can generate.
- **Not a sandbox or permission system.** Execution isolation belongs to the Agent Harness or the runtime beneath it.
- **No benchmark result is asserted here.** Any harness-effect measurement would have to hold the model and environment fixed and vary only Atlas, which this card does not report.

## 7. Citation

If you cite this card, please cite the repository and the CAR paper it follows:

- Atlas — <https://github.com/sunwenzhe-git/atlas> (Apache-2.0)
- *Harness Engineering for Language Agents: The Harness Layer as Control, Agency, and Runtime.* preprints 202603.1756, v2 (2026). <https://www.preprints.org/manuscript/202603.1756>
