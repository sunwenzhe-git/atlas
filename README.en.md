# Atlas — A Project Harness for AI-assisted development

<p align="left">
  <a href="https://www.npmjs.com/package/atlas-project-harness"><img src="https://img.shields.io/npm/v/atlas-project-harness.svg?label=version&color=blue" alt="Version" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="License" /></a>
  <a href="https://github.com/sunwenzhe-git/atlas/actions/workflows/tests.yml"><img src="https://github.com/sunwenzhe-git/atlas/actions/workflows/tests.yml/badge.svg?branch=main" alt="Tests on main" /></a>
  <a href="https://sunwenzhe-git.github.io/atlas/en/"><img src="https://img.shields.io/badge/docs-VitePress-green.svg" alt="Docs" /></a>
</p>

**How do you know a change works after a coding agent says it's done?** Atlas keeps requirements, acceptance criteria, tests and review records in your Git repository. A new agent or teammate can pick up the work without the original conversation.

Suppose a user changes a display name. A “Saved” message proves the toast appeared. It doesn't prove the change persisted. With Atlas, record the acceptance criterion up front: **reload the profile and check the new name**. Link it to an end-to-end test and inspect the result before accepting the change.

[中文 README](README.md) · [English overview](https://sunwenzhe-git.github.io/atlas/en/) · [What is Project Harness?](https://sunwenzhe-git.github.io/atlas/en/project-harness) · [Changelog](CHANGELOG.md)

## Quick start

You need Node.js 18+, Python 3.10+ and a Git repository. The built-in browser runner also needs Playwright and a browser in your project environment. You don't need them to install the CLI.

In a **terminal at your project root**, run:

```bash
npm install -g atlas-project-harness
atlas init
```

Press Enter to use `product/` for project assets. To use `docs/` instead, replace `atlas init` with `atlas init --assets-root docs` on the first run. Atlas records the choice in `atlas.config.yaml`. If your product spans several independent repositories, see the [multi-repo guide (Chinese)](https://sunwenzhe-git.github.io/atlas/guide/solution) before initializing the parent.

**Installation only sets up the tools.** Open the project in a coding agent that can load project skills. Choose one of these in the **agent chat**, not the shell:

| Project | Ask the agent | What to expect |
|---|---|---|
| Existing codebase | “Adopt Atlas in this project” or `/atlas-apply adopt` | Map existing code and record a minimal set of product facts. No speculative tests for old pages. |
| New project | “Build the initial Atlas baseline” or `/atlas-apply all` | Establish structure, product facts and acceptance cases in order. |

Confirm the application paths, roles and adapters in `product/stack-profile.yaml` with the agent. Back in the terminal, run:

```bash
atlas check --fast
```

If the profile still contains placeholders or `product/facts/facts.md` is missing, finish the setup in chat first. `--fast` skips E2E execution. `SKIP` means a check did not run; `N/A` means it doesn't apply. Neither is evidence of a passing test.

## From requirement to review

Ask the agent to implement the display-name change using Atlas and to confirm the acceptance criteria with you first. Here's what to look for:

1. **Confirm the requirement.** `atlas workflow requirement` creates a candidate. Record the affected domains, intended changes and baseline facts. `atlas workflow plan --requirement` needs a confirmed requirement, not a raw prompt.
2. **Scope the work.** `dispatch` prepares a task brief under `.atlas/tasks/`. The agent uses the `atlas-apply` skill to identify affected rules and cases before implementation.
3. **Test the behavior.** Run the project's tests. For browser acceptance, start the application in a test environment and use `atlas console` to watch the case run at [the local console](http://127.0.0.1:4190). Refresh structural facts and stage the intended changes.
4. **Review and close.** `atlas workflow verify` reviews the **entire staging area**. It doesn't run project tests by default; use `--check-cmd` to specify a command. If the session executor produces a review request, have an independent reviewer complete it, then rerun verification. `atlas workflow finish` checks the evidence and archives the task.

[Step-by-step commands (Chinese)](https://sunwenzhe-git.github.io/atlas/guide/quick-start#first-task) · [Review model (Chinese)](https://sunwenzhe-git.github.io/atlas/concepts/review)

## What stays in the repository

An **Agent Harness** manages tools, execution and context for a coding session. A **Project Harness** preserves project rules and evidence across sessions. Atlas works with your coding agent; it doesn't implement the application or make product decisions for you.

| Question | Asset | Default location |
|---|---|---|
| What's in the code today? | Structural facts: routes, APIs, models and test inventory | `.atlas/spec/structure/` |
| What should the product do? | Product facts: business rules and acceptance criteria | `product/facts/` |
| How can we verify it? | Acceptance cases, index, scripts and reviews | `product/e2e/` |

Use `atlas workflow status` to list tasks or `atlas workflow progress --unit PROFILE-01` to inspect one. `atlas check` adds the configured E2E checks when prerequisites are met. Review the individual results, not just the exit code.

## Maintenance and support

- `atlas upgrade` upgrades the active global CLI installation. `atlas update` refreshes the tools and skills inside the current project without changing the assets root. Both support `--dry-run`.
- Linux and macOS are supported. Windows supports Git Bash and native PowerShell / CMD (beta). [GitHub Actions](.github/workflows/tests.yml) covers Ubuntu, Windows Git Bash and native Windows. The macOS suite runs locally.
- [Contributing](CONTRIBUTING.md) · [Issue tracker](https://github.com/sunwenzhe-git/atlas/issues) · [Full documentation (Chinese)](https://sunwenzhe-git.github.io/atlas/)

## License

Code: Apache License 2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE). Documentation prose: [CC BY 4.0](docs/LICENSE). Citation metadata: [CITATION.cff](CITATION.cff).

`Atlas` and `Project Harness` are project names; the license does not grant trademark rights.
