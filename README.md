<h1 align="center">Engineering System</h1>

<p align="center">
  <strong>A canonical AI-assisted engineering lifecycle for designing, building, testing, releasing, operating, and evolving software.</strong>
</p>

<p align="center">
  Optimized for small, high-signal context, deterministic automation, and human-controlled product decisions.
</p>

<p align="center">
  <strong>English</strong> · <a href="README.ko.md">한국어</a> · <a href="https://engineering.datarelay.run">Human Handbook</a>
</p>

<p align="center">
  <strong>Real-world example:</strong> <a href="https://engineering.datarelay.run">engineering.datarelay.run</a>
</p>

<p align="center">
  <a href="https://github.com/datarelay-labs/engineering-system/actions/workflows/validate.yml"><img src="https://github.com/datarelay-labs/engineering-system/actions/workflows/validate.yml/badge.svg?branch=main" alt="CI"></a>
  <img src="https://img.shields.io/badge/GitHub-canonical-111827?style=flat-square" alt="GitHub canonical">
  <img src="https://img.shields.io/badge/AI-assisted-16A34A?style=flat-square" alt="AI-assisted">
  <img src="https://img.shields.io/badge/validation-affected--test--first-2563EB?style=flat-square" alt="Affected-test-first">
</p>

---

## Start with one instruction

> **Apply https://github.com/datarelay-labs/engineering-system to this project.**

That is the intended adoption entrypoint for a new or existing repository.

An AI agent should resolve the exact target repository, obtain the canonical Engineering System from the supplied URL, pin an immutable canonical baseline SHA, inventory the repository, preserve project-specific invariants, discover project-native tests and CI, apply the smallest compatible Engineering System surfaces, and fail closed when a decision cannot be inferred safely.

The target repository does not need to contain `tools/adopt.py` beforehand. The agent may use an authenticated GitHub integration or a separate temporary checkout of the canonical repository, then run the helper against the target root. For a brand-new project, establish the Git repository boundary first; `--allow-no-tests` is only a temporary bootstrap state while no executable test target exists.

The goal is not to replace a project's engineering reality. The goal is to make that reality **explicit, repeatable, testable, and easy for AI agents to consume**.

## What this system does

| Capability | What it provides |
|---|---|
| **Repository-aware adoption** | Inventories rules, tests, CI, release and operations signals before installing anything |
| **Minimal AI context** | Loads only the repository entrypoints and standards relevant to the current task |
| **Affected-test-first validation** | Uses the cheapest deterministic check that can disprove correctness before broad suites |
| **Session continuity** | Keeps active implementation state in repository-scoped GitHub AI Work Packets; Work Packet v3 binds the current owner intent and task kind to the next action instead of relying on giant handoff prompts |
| **Review discipline** | Requires actionable human or automated review feedback to be fixed or explicitly dispositioned before completion |
| **Release qualification** | Separates fast PR feedback from expensive release-candidate qualification and requires exact-HEAD evidence |
| **Operations feedback loop** | Feeds incidents, regressions and operational failures back into tests, runbooks, RCA, ADR or requirements |
| **Knowledge boundaries** | Keeps GitHub canonical; optional derived context and the human handbook are non-authoritative |

## The lifecycle

```mermaid
flowchart LR
    R["Requirements / Decisions"] --> D["Minimal Design Gate"]
    D --> I["Development"]
    I --> V["Affected Validation"]
    V --> P["Review / PR"]
    P --> Q["Release Qualification"]
    Q --> O["Operations"]
    O --> X["Incident / RCA"]
    X --> R

    G["GitHub<br/>Canonical Truth"] --> A["Optional<br/>Derived Knowledge"]
```

The owner retains product scope, final decisions, release approval, and human UX judgment. AI agents assist the engineering process; they do not silently broaden product scope.

## Quick start

### 1. Read-only adoption audit

```bash
python tools/adopt.py --root /path/to/project --audit
```

### 2. Managed adoption

After repository-specific rules, tests and CI ownership have been reviewed, the canonical helper installs only missing managed surfaces and pins the exact canonical baseline:

```bash
python tools/adopt.py \
  --root /path/to/project \
  --apply \
  --ack-rule-review \
  --ci-mode shared \
  --test-command "<project-native test command>"
```

If the repository already has mature native CI, map that ownership explicitly instead of adding a duplicate shared gate.

Engineering System 1.7.0 uses ChatGPT Chat as the default implementation runtime under the current execution profile and explicit owner intent. Adoption pins an immutable baseline; upgrades follow [ADOPTION](standards/ADOPTION.md).

### 3. Qualify the adoption

```bash
python tools/check-adoption.py --root /path/to/project
```

Adoption is not PASS because files exist. Structural validation and the required project-native smoke/affected evidence must succeed.

Existing supported managed repositories upgrade through the fail-closed `tools/upgrade-adoption.py` path rather than blindly rerunning initial bootstrap. Once adoption is qualified, feature, bugfix, testing, review, release, operations, incident, and retirement work automatically route through the repository entrypoint, project metadata, relevant canonical standard, and deterministic evidence; there is no separate lifecycle activation step.

## Default execution model

```text
change
 -> affected tests
 -> cheap deterministic PR guardrails
 -> review feedback handled
 -> merge

release candidate
 -> fast release preflight
 -> full deterministic qualification
 -> lifecycle / platform
 -> performance / resilience
 -> operational E2E
 -> exact-HEAD release
```

Do not run multi-hour full suites on every PR. Do not continue expensive downstream qualification while a known blocking deterministic failure exists.

## Canonical standards

| Domain | Canonical standard |
|---|---|
| Core lifecycle, roles, Definition of Done | [`standards/CORE.md`](standards/CORE.md) |
| Minimal design gate | [`standards/DESIGN.md`](standards/DESIGN.md) |
| Development, bugs, refactor, compatibility, migration, dependencies | [`standards/DEVELOPMENT.md`](standards/DEVELOPMENT.md) |
| Quality, regression, UX, compatibility, performance/resilience | [`standards/QUALITY.md`](standards/QUALITY.md) |
| Test levels, affected selection, trigger semantics | [`standards/TESTING.md`](standards/TESTING.md) |
| Security, secrets, dependency/OSS/supply chain | [`standards/SECURITY.md`](standards/SECURITY.md) |
| Version, artifacts, qualification, upgrade, rollback | [`standards/RELEASE.md`](standards/RELEASE.md) |
| Operations, observability, backup/restore, incidents, DR | [`standards/OPERATIONS.md`](standards/OPERATIONS.md) |
| Product Master/OpenSpec/ADR/Wiki source-of-truth roles and optional knowledge index | [`standards/KNOWLEDGE.md`](standards/KNOWLEDGE.md) |
| User acceptance and real user execution | [`standards/USER_ACCEPTANCE.md`](standards/USER_ACCEPTANCE.md) |
| Independent AI QA | [`standards/AI_QA.md`](standards/AI_QA.md) |
| Optional skills and trusted permissions | [`standards/SKILLS.md`](standards/SKILLS.md) |
| AI session continuity and repository-scoped Work Packets | [`standards/SESSION_CONTINUITY.md`](standards/SESSION_CONTINUITY.md) |
| Provider-guidance alignment, policy layers, and scaffolding lifecycle | [`standards/PROVIDER_GUIDANCE.md`](standards/PROVIDER_GUIDANCE.md) |
| Official external standards and guidance — informative coverage/gap map | [`standards/EXTERNAL_REFERENCES.md`](standards/EXTERNAL_REFERENCES.md) |
| Automated repository adoption and qualification | [`standards/ADOPTION.md`](standards/ADOPTION.md) |
| Core/adapters and deterministic enforcement | [`standards/ENFORCEMENT.md`](standards/ENFORCEMENT.md) |

## Core and adapters

The core standard is tool-agnostic. Tool-specific instructions are adapters.

See [`adapters/README.md`](adapters/README.md).

A managed adopted repository normally contains:

```text
AGENTS.md
.engineering/project.yaml
.engineering/tests.yaml
.engineering/release.yaml
.github/ISSUE_TEMPLATE/ai-work-packet.md
.github/workflows/engineering-system.yml
```

Project-specific rules that are valid or stricter than the canonical standard are preserved.

## Context rule

Always load:

```text
AGENTS.md
.engineering/project.yaml
```

Then load test/release metadata and only the standards or specifications relevant to the task.

Do **not** preload the entire Engineering System, Wiki, historical discussions, or unrelated project context.

## Three on-demand decision guides

For material decisions and uncertain claims, use [Design Principles](docs/agent-workflow/DESIGN_PRINCIPLES.md), [Project Goals](docs/agent-workflow/PROJECT_GOALS.md), and [Empirical Research](docs/agent-workflow/EMPIRICAL_RESEARCH.md). These are concise application guides for the existing standards, not extra mandatory gates, new product requirements, or a new orchestration system. Keep accepted goals and test evidence in the project's existing canonical artifacts.

## Source of truth

> **GitHub is normative. Optional derived context is non-authoritative.**

Code, tests, specifications, commits, PRs, CI evidence, release evidence, and accepted durable decisions belong in canonical Git/GitHub artifacts.

The [human handbook](https://engineering.datarelay.run) and optional organization adapters provide derived context. Canonical Git/GitHub state wins; see [KNOWLEDGE](standards/KNOWLEDGE.md).

## Design principles

- Keep the system lightweight enough for a solo developer using AI-assisted development.
- Prefer existing GitHub and project-native capabilities over custom platforms.
- Add process only when it removes repeated manual work or materially improves correctness.
- Preserve stricter project-specific invariants.
- Fail closed on ambiguous or destructive decisions.
- Never weaken enforcement or validation merely to obtain PASS.
- Never reuse historical PASS evidence for a different source revision.

---

<p align="center">
  <strong>Conversation is temporary. Durable engineering state belongs in the repository.</strong>
</p>

<p align="center">
  Start with <a href="standards/CORE.md"><code>standards/CORE.md</code></a> ·
  Adoption: <a href="standards/ADOPTION.md"><code>standards/ADOPTION.md</code></a> ·
  Handbook: <a href="https://engineering.datarelay.run">engineering.datarelay.run</a>
</p>
