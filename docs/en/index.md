# What is Atlas?

Atlas is a **Project Harness**: an engineering harness that lives inside your repository and governs the
whole lifecycle of AI-assisted software work.

It is not an agent. It is the structure the agent works inside.

> The documentation site is written in Chinese. This page is a language-neutral entry point: it explains
> the model without restating rules, counts or file locations, which stay in the Chinese source of truth.
> [中文文档首页](https://sunwenzhe-git.github.io/atlas/)

## The problem

Giving a coding agent more freedom makes code arrive faster, but not necessarily shipped. The failure
modes are structural rather than accidental:

- a long session is compressed, earlier decisions are forgotten, and the architecture is rebuilt;
- the agent reports success while nothing was persisted, because transient UI feedback was taken as proof;
- the contract, the implementation and the tests drift apart until nobody knows which one is true;
- the agent that wrote the code reviews the code and finds no problems.

None of these are solved by a better prompt. They are solved by making the expected state explicit and
letting machines compare it with reality.

## The idea

Atlas separates two planes:

- **The project plane** separates what the code does today (structural facts) from what users should expect (business rules, acceptance criteria and test cases).
- **The requirements plane** tracks a single change from a confirmed requirement to tasks, implementation and review.

Before implementation, agree on what should change. For example, a successful display-name edit should survive a page reload. A “Saved” message alone doesn't establish that.

## Core concepts

**Contract / expected assets.** The intended state of the system is kept as first-class repository assets,
not as conversation history. They are the reference against which implementation is judged.

**Rings.** The assets are organized as rings. One ring records what the codebase actually contains, another
states what the product should be, and another proves acceptance against a real running application. Each
ring has a single owner and a single output location.

**Gates.** `atlas check` compares declarations with the available evidence. A `FAIL` blocks the check; a `WARN` flags something to inspect. `SKIP` means the check didn't run and `N/A` means it doesn't apply. Neither counts as a passing test.

**Assembly and adoption.** In your project root, install the CLI with `npm install -g atlas-project-harness` and run `atlas init`. Then use `/atlas-apply adopt` for an existing project or `/atlas-apply all` for a new one in your coding agent's chat. Confirm the project profile and run `atlas check --fast` in the terminal. This quick check doesn't run end-to-end tests.

**Apply.** Apply is the orchestration step that compiles a requirement, or an existing codebase, into the
project-level assets. It runs before implementation, not after.

**Workflow.** The execution layer plans a task, dispatches only the facts and conventions relevant to the
files being touched, verifies the change independently, and closes the task out with a receipt.

**Seals.** A seal records which version of the upstream assets a change was checked against.

**Independent review.** An external CLI or a separate agent with a fresh context reviews the change without editing it. `atlas workflow verify` reviews staged changes; it doesn't run project tests by default.

## What Atlas is not

- It is not a code generator and not an agent runtime.
- It is not a template that is used once and abandoned.
- It is not a documentation tool that stores prose far away from the code. Everything lives in Git.
- It is not a substitute for product judgement. It makes the expected state checkable; people decide what
  the product should be.
- It is not a promise that the agent is right. It is a way to make the agent's claims falsifiable.

## Where to go next

- [What is Project Harness?](/en/project-harness)
- [Install and run the quick start](https://sunwenzhe-git.github.io/atlas/guide/quick-start)
- [Read the architecture overview](https://sunwenzhe-git.github.io/atlas/concepts/architecture)
- [Understand the gate system](https://sunwenzhe-git.github.io/atlas/gates/iron-gates)
- [English README](https://github.com/sunwenzhe-git/atlas/blob/main/README.en.md)
