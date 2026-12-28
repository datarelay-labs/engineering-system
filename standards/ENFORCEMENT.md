# Engineering System Enforcement

The Engineering System is useful only if agents and CI actually consume it.

## Applicability

The global default applies to every software/product engineering project the owner works on with AI assistance, regardless of GitHub organization, repository owner, product name, or project location.

The canonical standard lives in `datarelay-labs/engineering-system`.

## Core vs adapters

The Engineering System core is agent-agnostic:
- `standards/*`
- `.engineering/*` contract
- deterministic GitHub gates
- evidence and release rules

Tool-specific behavior is implemented through adapters:
- runtime-specific Custom/Project Instruction adapter
- future AI-tool adapters

An adapter may translate the core rules into tool-specific instructions but must not weaken them.

## Governance root-of-trust migration

Base-owned governance code must be able to validate a candidate without executing candidate-controlled governance code. A change to a governance root-of-trust surface is therefore a versioned migration, not an ordinary policy edit.

Root-of-trust surfaces currently include:
- `tools/governance_floor.py`;
- `.engineering/requirements-engineering-system.txt`;
- for the canonical repository, `.github/workflows/governance-floor.yml`.

`engineering_system.policy_epoch` represents canonical policy freshness. `engineering_system.governance_epoch` is repository-local root-migration generation and starts at zero.

For a new root-of-trust migration:
- keep `engineering_system.policy_epoch` equal to the canonical policy epoch for the selected baseline;
- increment `engineering_system.governance_epoch` by exactly one;
- add/update `.engineering/governance-migration.yaml` with `contract_version: 2`;
- bind `base_sha` to the exact target-base commit and record matching `from_governance_epoch` / `to_governance_epoch`;
- list the exact changed root surfaces with each candidate Git blob SHA;
- set `requires_exact_head_validate: true` and `automation_eligible: false`;
- record a bounded non-empty rationale.

Historical `contract_version: 1` manifests that bind `from_policy_epoch` / `to_policy_epoch` remain readable so existing repository history is not rewritten. The one cutover change that introduces governance generation into a repository whose base-owned floor only understands v1 must itself use the old v1 exact-`policy_epoch + 1` contract; after that base owns the v2-aware floor, new root migrations use v2. If that legacy exact +1 step would put an adopted repository above the canonical `policy_epoch`, the upgrade fails closed instead of creating a locally newer policy epoch.

The base-owned governance floor reads the candidate manifest and candidate blobs as data only. The manifest normally binds the exact target-base SHA. If that target base advances after the manifest was created, the recorded base may be reconciled only when it is an ancestor of the current target base and the engineering_system authority state plus every guarded governance surface have identical Git blobs at both base commits. Any policy freshness, governance generation, or governed-surface change keeps the stale base binding blocked. The floor also rejects an invalid base lineage, generation jump, incomplete/extra surface set, or candidate blob mismatch. Candidate root-of-trust code is not used to authorize itself.

### Where the floor runs

Since December 2, 2026, GitHub does not run `pull_request_target` in public repositories. The floor therefore runs on `pull_request`: in a product as the `governance-floor` job of the pinned `adoption-compliance.yml`, in this repository as the `governance-floor` job of `validate.yml`. It has read-only access and no secrets, checks out the base commit, runs the base commit's own checker, and reads the candidate as data only. Do not re-enable `pull_request_target` with an Actions policy exception for this.

On `pull_request` GitHub takes the workflow file from the candidate, so a candidate could leave the job out. The branch protection of the default branch must therefore list the floor as a required check; a check that does not report blocks the merge.

The older `pull_request_target` trigger and its `governance-floor` job in a product's `engineering-system.yml` end in `startup_failure` and may be removed, both together, once the product's default branch has a checker that accepts it.

The migration manifest is evidence, not authority. A root-of-trust migration additionally requires explicit current owner approval recorded in the trusted ACTIVE Work Packet for that migration. Root-of-trust migration evidence never grants merge authority and is never eligible for automatic merge.

The ordinary PR validation workflow executes the candidate's deterministic tests on the exact candidate HEAD with its normal read-only CI boundary. After this migration contract is established on the base branch, a future root-of-trust migration is merge-ready only when the base-owned floor passes, exact-head validation passes, current owner approval is present, and actionable review findings are dispositioned.

For migration from an older supported base, follow the exact base-owned contract and
[ADOPTION](ADOPTION.md#legacy-governance-bridge-and-truthful-completion).
The historical self-change bootstrap disposition is retired; it grants no current
exception to the base-owned gate.

## Context-loading enforcement

Always read:
- `AGENTS.md`
- `.engineering/project.yaml`

Read only when relevant:
- `.engineering/tests.yaml` for implementation/debugging/testing
- `.engineering/release.yaml` for release/version/artifact work
- the relevant Engineering System standard(s)
- relevant product specification/ADR/runbook material

Do not preload every standard, Wiki page, archive, or historical discussion.

## Mutating side effects and safe retry

A transient transport failure does not prove that an external mutation failed.

For agent/coordinator actions that may create, send, publish, deploy, modify, or delete external state, classify the action as one of:

- `READ_ONLY`
- `IDEMPOTENT`
- `IDEMPOTENCY_KEYED`
- `NON_IDEMPOTENT`
- `IRREVERSIBLE`

Retry policy:

- read-only/idempotent actions may use bounded transient retry when other safety rules allow;
- idempotency-keyed actions must reuse a stable operation key for the same intended mutation;
- after timeout, disconnect, or another ambiguous outcome on a mutating action, reconcile the authoritative external state before retrying;
- do not blindly repeat non-idempotent/irreversible actions such as sending a message, creating duplicate Issues/PRs/resources, publishing/releasing, deploying, rotating credentials, or destructive mutation;
- if actual outcome cannot be determined safely, yield/block for reconciliation rather than guessing.

This rule composes with approval, permission, and replay protections; it does not replace them.

Coordinator reconciliation for that classification is `python3 tools/coordinator.py plan --facts <facts.json>`. The planner reads structured facts and emits one bounded decision. Ambiguous mutation facts yield `RECONCILE_AMBIGUOUS` before retry. The planner itself does not spawn processes, mutate GitHub, merge, send messages, or stop sessions.

A bounded watch re-entry is `python3 tools/coordinator_watch.py evaluate --facts <facts.json> --watch-state <state.json>`. The evaluator calls the planner and emits one result. It does not spawn processes, call GitHub, merge, send owner notifications. Ambiguous mutation facts yield `BLOCK_RECONCILIATION` and authorize no retry. A watch class cannot emit another class's authority. Caller subject overrides, observations older than the latest accepted observation, and an exhausted transient retry budget fail closed. Notification keys include the coordinator decision. Host scheduling and delivery stay outside this evaluator.

The run-once host is `python3 tools/coordinator_watch_host.py run-once --request <request.json>`. It locks one canonical watch identity, calls the evaluator, refetches authoritative facts with `collect_authoritative` through trusted `/usr/bin/gh`, and delivers at most one typed action after `send_effect` returns a durable receipt. The dispatch is reserved for that effect before send and consumed only after the receipt. Caller `PATH`, commands, URLs, fact files, packet machine-fact text, and non-canonical state paths fail closed. A held lock, stale revision, stale subject, stale branch, pinned worktree branch or HEAD mismatch, missing or different claim worktree, resource or WIP denial, ambiguous send, foreign dispatch reservation, or missing trusted dispatch yields zero actions and does not stop unrelated sessions.

Ordinary authenticated GitHub Issue/PR coordination uses the fresh authoritative Work Packet plus current branch/HEAD facts directly; it does not require the trusted external-write adapter. For a high-risk external Issue/PR mutation represented by the worker-adapter mutation schema, classify it with `python3 tools/worker_adapter.py evaluate --request-json <facts.json>` and proceed only on `APPLIED`; `STALE_WORKER` authorizes no write and `RECONCILE_AMBIGUOUS` must be reconciled before retry. A production shell/deploy effect is a different typed boundary: mint it only through the fixed trusted production coordinator/signer and execute it only after `python3 tools/skills-contract.py authorize` returns `ALLOW` for the exact `shell.production_write` request. On a root-only production host with no GitHub credential, that coordinator may use only the separately installed root-owned production approver policy plus public GitHub Work Packet/repository evidence; this production-only basis never grants ordinary repository or GitHub mutation authority. Neither path may be replaced by caller-supplied permission, direct signer invocation, or a fabricated adapter result.

## Agent-facing tool contract

Tools intended for AI agents should be designed for reliable selection and bounded context use:

- give tools clear, non-overlapping purposes and stable names/namespaces;
- prefer typed/machine-readable inputs and stable machine-readable error reasons;
- default to bounded output with filters, range selection, pagination, or concise summaries;
- retain a deterministic path to retrieve fuller/raw evidence when needed;
- avoid exposing broad tool/MCP surfaces when the current task needs only a small subset;
- treat tool-selection success and task completion as quality signals, not API success alone.

Do not add another tool when an existing task-relevant tool already provides the same authority and oracle.

## Evidence-based access diagnosis and reporting

Before claiming missing tools or access, discover the connected task-relevant integration. Invoke a minimal authorized operation when an applicable action is exposed; use the first real repository read, status check, or requested edit rather than inventing a separate permission preflight. Do not create test Issues, probe unrelated hosts, enumerate every connector, expose credentials, or request wider permissions just to prove access.

Distinguish not yet discovered, no applicable action exposed, invalid arguments, transport/authentication failure, an observed permission denial, and an explicit platform/tool block. If discovery exposes no applicable action, report that discovery result; do not fabricate an attempted action. A sandbox-only limitation does not establish remote unavailability. Successful reads prove reads, not writes; one path/account/repository result does not cover another.

Reuse successful same-session, same-target, same-action evidence unless a fresh failure or scope change invalidates it. A new chat verifies access with its first necessary operation, not a remembered guarantee or an assertion that the previous chat lacked tools. Honor existing approvals and technical boundaries. Never route around an explicit denial. One failed effect does not block independent authorized actions.

Report plainly: what actually completed; what was attempted and failed, including tool/action, target and sanitized error; what was not attempted; and the specific user action genuinely required, if any. Never attribute a failure to platform safety, missing tools, or account permissions without an observed result supporting that cause. Do not conflate local excerpt/unit tests with development-server regression, GUI execution, remote changes, or delivered GitHub writes. A list of unfinished work is not itself a blocker diagnosis. When a necessary action is available and authorized, execute it instead of ending with a disclaimer.

Repository templates are not installed ChatGPT settings. Editing them does not update existing chats or the user's project/custom instructions. Deterministic policy/migration checks are not live-agent compliance evidence. Confirm rollout in each target and report those boundaries separately.

## Repository entrypoint

Every adopted repository must contain:
- `AGENTS.md`
- `.engineering/project.yaml`
- `.engineering/tests.yaml`
- `.engineering/release.yaml`

Current managed adoption also requires:
- repository-scoped AI Work Packet Issue template
- immutable engineering_system.baseline and matching pinned engineering-system.yml workflow
- explicit operations posture, production incident/runbook requirements and native CI ownership
- merge-gate enforcement state (verified, advisory or unknown) and pinned enforcement reconciliation
- design/incident routing in AGENTS.md

The read-only reconciliation compares the declared merge-gate state with observable live GitHub rulesets. Unverifiable declared verified state or observable verified/advisory drift fails; unknown is allowed only when visibility genuinely is unavailable. See the live reconciliation section below.

Use `standards/ADOPTION.md` and `tools/adopt.py` for managed adoption. Existing repository rules must be classified before destructive cleanup.

## Deterministic CI compliance

Adopted repositories should validate required Engineering System files and use fast affected PR checks.

Shared workflows must not force duplicate project-native qualification. Expensive full-suite/lifecycle/platform/performance/operational gates belong at the appropriate release boundary.

Adoption compliance fails closed when ordinary PR validation duplicates the same native workflow through overlapping push+pull_request, and when expensive release_gate scenarios are default affected/pr work or are invoked unconditionally by ordinary PR jobs.

## Fail-closed behavior

Missing or contradictory mandatory engineering context is a configuration defect. Do not silently continue as if repository-specific compliance had been established.

## Enforcement chain

```text
global AI adapter
 -> repository AGENTS / tool adapter
 -> minimal relevant .engineering metadata
 -> pinned Engineering System
 -> deterministic affected checks
 -> release preflight
 -> exact-candidate qualification
```


## Live GitHub enforcement reconciliation

Workflow existence is not evidence that merge blocking is active.

For current managed adopted repositories:

```text
project.yaml merge_gate_status
        +
live default-branch GitHub rulesets
        ↓
reconciliation
```

`verified` means an active default-branch rule requires both pull requests and one or more status checks. `advisory` means the repository automation may run but those merge gates are not both enforced. `unknown` is reserved for cases where live enforcement cannot be observed safely.

The reconciliation workflow is read-only. The Engineering System does not silently create or relax GitHub administrative rulesets.
