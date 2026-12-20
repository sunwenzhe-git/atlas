# Project Harness — Atlas (`atlas-project-harness`)

> Full-lifecycle Project Harness & workflow governance engine for AI-assisted software engineering.

<p align="left">
  <a href="https://www.npmjs.com/package/atlas-project-harness"><img src="https://img.shields.io/npm/v/atlas-project-harness.svg?label=version&color=blue" alt="Version" /></a>
  <img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="License" />
  <img src="https://img.shields.io/badge/tests-passing-success.svg" alt="Tests" />
  <a href="https://sunwenzhe-git.github.io/atlas/"><img src="https://img.shields.io/badge/docs-VitePress-green.svg" alt="Docs" /></a>
</p>

> **English overview.** The full documentation site is written in Chinese. Start here, read the dedicated
> [What is Project Harness?](https://sunwenzhe-git.github.io/atlas/en/project-harness) definition page, or browse the
> [official docs](https://sunwenzhe-git.github.io/atlas/) and [English entry](https://sunwenzhe-git.github.io/atlas/en/).
> 中文版见 [README.md](README.md)。

> **Coding agents have an Agent Harness. The whole project lifecycle needs a Project Harness.**
>
> An Agent Harness governs how the worker (the model) calls tools inside a single task. Real software
> engineering also needs a harness *inside the repository* that guards the whole lifecycle: expected
> assets first, strict machine reconciliation, and human final acceptance. Atlas provides that harness.

---

## Agent Harness vs. Project Harness

**Project Harness** is a repository-level AI engineering governance model defined and engineered into executable gates by **Atlas (`atlas-project-harness`)**. In modern AI coding, an **Agent Harness** (such as Claude Code, Cursor, Codex, or Pi Agent) acts like the operating system around the LLM (CPU): it manages tool calls, sandboxes, context windows, and session memory. A **Project Harness** lives *inside the Git repository itself*—persisting across agent switches—to govern the entire software lifecycle:

| Layer | Computer Analogy | Examples | What It Solves |
|---|---|---|---|
| **LLM** | CPU / Compute | Claude, GPT, Gemini | Pure reasoning and code generation |
| **Agent Harness** | Operating System (OS) | Claude Code, Cursor, Codex, Agent SDK | Tool calls, sandbox, context, session loop |
| **Project Harness** | Repository Engineering Framework | **Atlas (`atlas-project-harness`)** | Expected assets, structural facts, machine gates, E2E acceptance |

Without a Project Harness, an Agent Harness alone still suffers from four structural failure modes: **incomplete code recall**, **code drift**, **documentation drift**, and **test fakery** (relaxing or skipping assertions to report "all tests passed").

## What Atlas is

Atlas is a project-level engineering harness, or **Project Harness**, for AI-assisted development.
It does not generate your application code and it does not replace your coding agent. It defines and
enforces the physical order of the repository:

- what the system is supposed to be (business rules, acceptance criteria, structural facts, acceptance cases);
- what the codebase actually is right now (extracted structure facts);
- whether the two agree, judged by machines rather than by the agent that wrote the code.

An agent can claim "done". Atlas answers the question with gates and exit codes.

## Problems it targets

- **Context loss.** Long sessions get compressed; decisions get forgotten and architecture is rebuilt from scratch.
- **False completion.** A form is rendered, a toast says "saved", nothing is persisted.
- **Single-source collapse.** Contracts, code and tests drift apart; fixing one thing breaks another.
- **Formal self-review.** The same agent that wrote the code reviews it and finds nothing.

## Core concepts

| Concept | What it means |
|---|---|
| **Contract / expected assets** | The repository keeps the intended state as first-class assets: a project-level Product Facts with acceptance criteria, extracted structural facts, and real end-to-end acceptance cases. |
| **Rings** | The asset system is organized as rings: a structure baseline (what exists), a project-level Product Facts (what should be true), and acceptance cases (how "true" is proven). |
| **Gates** | Machine reconciliation between declared assets and actual code. A gate fails with a non-zero exit code; it cannot be talked out of a verdict. |
| **Assembly vs. adoption** | `atlas init` only *assembles* the harness. *Adoption* is the act of producing the expected assets for a project. Assembly is not adoption. |
| **Apply** | The single orchestration skill that compiles a requirement (or an existing codebase) into the project-level expected assets before implementation starts. |
| **Workflow** | The execution layer: plan a task, dispatch the relevant facts and conventions into the agent's context, verify independently, then close out. |
| **Seals** | Signed acceptance records that bind a task to the upstream assets it was accepted against, with history-safe semantics. |

## Install

Requires Node.js 18+ and Python 3.10+. See the [Chinese README](README.md) or the
[quick start](https://sunwenzhe-git.github.io/atlas/guide/quick-start) for details.

**Platform support & CI matrix:**

| Environment | Support Level | CI Runner Coverage |
|---|---|---|
| Ubuntu / POSIX (Linux) | Supported | `ubuntu-22.04` (`ubuntu-posix`: PR smoke + full suite before release / schedule) |
| macOS | Supported | `macos-15` (`macos`: PR smoke + full suite before release / schedule) |
| Windows + Git Bash | Available | `windows-2022` (`windows-git-bash`: PR smoke + Git Bash/`install.sh` + full suite) |
| Windows native (PowerShell / CMD) | **Beta** | `windows-2022` (`windows-native`, Git Bash isolated via `ATLAS_DISABLE_GIT_BASH=1`: PR smoke + full suite) |

PR runs execute `tests/ci_smoke.list`; scheduled runs, manual full dispatches (`full_suite=true`), and releases via `scripts/release.py` gate on all four runners.

```bash
# Install the CLI globally
npm install -g atlas-project-harness

# Assemble the harness in your project
cd your-project
atlas init

# Optional: keep documentation in an existing directory
atlas init --assets-root docs
```

The first `atlas init` asks for the project-level assets root and records it in `atlas.config.yaml`.
Later commands read that configuration and do not ask again.

## Upgrade and update

- **Upgrade the CLI itself:** `atlas upgrade` upgrades the installation that is *currently running* — it
  installs into the npm prefix that owns that installation and does not touch a different copy elsewhere
  (for example one in a system directory). If it detects two installations it prints both paths and the
  one in effect, and refuses with non-sudo guidance when the target is not writable. Flags:
  `--tag beta`, `--dry-run`.
- **Refresh the in-project harness:** `atlas update` safely refreshes the assembled assets and platform
  skill stubs, reconciles version stamps, and protects business configuration from being overwritten.

## First steps

- **Existing project:** ask the agent to adopt Atlas, or run `/atlas-apply adopt`.
- **New project:** run `/atlas-apply all`.
- **Daily work:** just describe the task. The workflow compiles the expected assets before implementation
  and verifies the result before close-out.
- **Health check:** `atlas check --fast`.

## What Atlas is not

- Not a code generator, and not an agent runtime.
- Not a one-shot scaffold that disappears after the first run.
- Not a note-taking app or a cloud service: contracts, gates and cases live in your Git repository.
- Not a replacement for human judgement. It makes the expected state machine-checkable; it does not
  decide what the product should be.

## Documentation

- Documentation site (Chinese body): <https://sunwenzhe-git.github.io/atlas/>
- English conceptual overview: <https://sunwenzhe-git.github.io/atlas/en/>
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- Contributing: [proposals/README.md](proposals/README.md)

## License

Apache License 2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE). Documentation prose is licensed under
CC BY 4.0; see [docs/LICENSE](docs/LICENSE). Citation metadata is in [CITATION.cff](CITATION.cff).

`Atlas` and `Project Harness` are project names; the license does not grant trademark rights.

---

<p align="center">
  <b>Atlas</b> — engineering determinism for AI-assisted software.<br>
  Built with rigor. Governed by machines.
</p>
