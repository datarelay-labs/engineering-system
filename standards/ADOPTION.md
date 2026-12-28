# Engineering System Adoption Standard

## Goal

A user or AI agent should be able to point at a software repository and say:

> Apply https://github.com/datarelay-labs/engineering-system to this project.

The result should be a bounded, reviewable adoption that preserves project-specific rules, discovers existing tests and CI, installs the common Engineering System entrypoints, wires deterministic PR validation, and proves the adoption before it is considered complete.

Adoption is not permission to redesign the product, replace native CI, weaken tests, or rewrite repository-specific invariants.

## Delivery responsibility before adoption

Resolve any current owner-specific delivery assignment before planning a repository rollout
(`standards/CORE.md` describes the generic ownership contract; the canonical checkout
may include `.engineering/owner-delivery.md` for this owner's organization assignments).

- For **delegated consumers**, the Engineering System steward finalizes common standards
  and verification contracts, then updates that product's **existing GitHub roadmap Issue**
  with a pinned canonical PR/SHA, affected project surfaces, migration and rollback
  implications, product-owned implementation tasks, deterministic affected tests, applicable
  user-gate contracts, and acceptance evidence. Re-read the persisted Issue before claiming
  handoff. Do not modify product source, worktree, PR, CI, or claim product E2E from this
  coordination step. The product chat performs and verifies adoption itself.
- For **directly assigned consumers**, the steward owns the real repository adoption:
  inspect `AGENTS.md` and `.engineering/project.yaml`, honor current owner/Work Packet
  authority and dirty work, implement compatible changes, run the cheapest affected tests,
  commit/push ordinary changes, reconcile CI/reviews, and record the exact remaining gates.
  Use a separate worktree/branch when existing workers or changes require isolation.
- An organization name is an **owner-scoped delivery choice**, not a core rule, a runtime
  override, a grant of high-risk authority, or a reason to supersede a product's current
  executable first action. Previously blocked effects stay blocked. Do not duplicate
  roadmaps or Work Packets for micro-steps; preserve owner-controlled source work.

## Adoption trigger

When a user asks to apply, adopt, bootstrap, migrate to, or align a repository with the Engineering System:

1. Resolve the exact target repository and current branch/worktree.
2. Resolve the canonical Engineering System source from the supplied repository URL and identify an immutable canonical baseline SHA.
3. Read this standard and only the other standards needed for discovered conflicts.
4. Inventory the repository before writing files.
5. Prefer the deterministic adoption tool from the canonical Engineering System source for mechanical installation.
6. Keep semantic decisions visible and fail closed when they cannot be inferred safely.

## Link-only bootstrap and canonical source acquisition

The target repository does not initially contain `tools/adopt.py`. A link-only request therefore requires the agent to obtain the canonical Engineering System source first rather than inventing or reconstructing the helper.

Use one of these bounded approaches:

- read the canonical repository through an authenticated GitHub integration and materialize the required canonical files/tooling in a temporary workspace, or
- clone/fetch `datarelay-labs/engineering-system` into a separate temporary/tooling checkout.

Before applying changes, resolve and record the exact canonical commit SHA that will become the target repository's immutable `engineering_system.baseline`. Run the canonical `tools/adopt.py` from that canonical checkout against the target repository root.

Do not:
- copy an unpinned `main` snapshot into the product repository and call it the baseline
- assume the target repository already has the adoption helper
- modify the target merely to make the bootstrap tool available
- treat handbook, retired knowledge-system, or optional derived-context content as a substitute for the canonical repository

After adoption, the target repository's generated entrypoints and pinned baseline are sufficient for normal lifecycle work; the target does not need to vendor the whole Engineering System.

## New or empty projects

A brand-new project still needs an explicit Git repository boundary before managed adoption because branch/HEAD/history are part of the safety and evidence model.

For a genuinely new repository with no executable product code yet:

1. establish or initialize the intended Git repository and origin/ownership boundary
2. run the same inventory/adoption flow
3. do not invent product architecture, frameworks, release commands, or operational contracts that the owner has not decided
4. use `--allow-no-tests` only when the repository genuinely has no executable test target yet
5. keep test/release/operations metadata conservative until real project-native commands exist
6. once executable implementation begins, establish real project-native tests and update the affected-test contract before treating normal development/release qualification as complete

`--allow-no-tests` is an explicit bootstrap state, not a permanent exemption from testing for a software project.

## Phase 1 — inventory

Record:

- repository root, origin, branch, HEAD, and dirty state
- languages/frameworks/package managers
- existing build/test/lint/typecheck commands and package-manager scripts
- existing CI workflows and release workflows
- source/test directory layout
- existing AI instruction surfaces such as AGENTS.md, CLAUDE.md, and repository-specific agent files
- release/version/artifact sources
- product-specific architecture, security, persistence, migration, API, operational, and compatibility invariants
- production/deployment signals, runbook/incident expectations, and release/rollback ownership
- candidate domain boundaries for affected-test mapping
- whether repository checks are actually merge-blocking or only advisory

Do not infer that an existing rule is obsolete merely because a canonical rule exists.

## Phase 2 — classify existing rules

Every pre-existing AI/engineering rule touched by adoption must be classified as one of:

- KEEP — valid project-specific rule
- KEEP_STRICTER — valid rule stricter than the common standard
- DUPLICATE — same invariant already supplied by the Engineering System
- CONFLICT — contradicts current product truth or the canonical Engineering System
- OBSOLETE — references retired behavior/tooling
- UNKNOWN — cannot be classified safely yet

KEEP and KEEP_STRICTER rules survive adoption.

DUPLICATE rules may be removed only after the canonical replacement is installed.

CONFLICT, OBSOLETE, and UNKNOWN require explicit evidence or owner review before destructive cleanup.

## Phase 3 — deterministic bootstrap

Use:

```bash
python tools/adopt.py --root /path/to/project --audit
```

The audit is read-only.

After repository-specific commands and rule classifications are known, apply with explicit inputs when discovery is ambiguous:

```bash
python tools/adopt.py \
  --root /path/to/project \
  --apply \
  --ack-rule-review \
  --ci-mode shared \
  --test-command "<project-native affected/full test command>"
```

The tool installs only missing generated surfaces by default. It does not overwrite existing project files. Optional orchestration helpers (coordinator, watch, worker adapter, implementation preflight) run from the canonical checkout and are not installed; an existing copy may be kept, in which case upgrades refresh it, or deleted.

Efficiency telemetry is stored under the adopted repository Git directory (`engineering-system/telemetry/` inside `git rev-parse --absolute-git-dir`), so adoption does not rewrite `.gitignore` to create that boundary. Test scenarios may declare optional `cost`, `estimated_seconds`, `timeout_seconds`, `agent_default`, and `scope` metadata so agents can choose the cheapest safe check deterministically; older manifests remain valid and use conservative level-based cost inference.

For repositories with a known release qualification command, also provide `--release-command`. Provide `--preflight-command` only when the command is a genuinely cheap deterministic release blocker.

For production-oriented repositories, pass `--operations-mode production`. The generated project profile then requires runbook/incident handling and the release profile requires operational E2E plus public smoke. If deployment signals exist while maturity is not clearly production/non-production, automatic mode fails closed for review instead of silently writing `production_oriented: false`.

For a user-facing product, also pass `--user-facing`, identify the actual primary public surface, and provide both user-test contracts. Before setting `--user-gate-contracts-reviewed`, a human/authorized engineering review must confirm that **both repository-local contracts** require contract-first execution, execution-profile-selected direct persona ownership, wrapper/script non-substitution, complete finding exhaustion, final report/readback/offboarding, targeted affected scenario/journey convergence after remediation, and one brand-new complete confirmation rerun only after the frozen findings are targeted-clean. The flag is an explicit review acknowledgement; adoption must not infer these semantics merely because the files exist.

```bash
python tools/adopt.py \
  --root /path/to/project \
  --apply \
  --user-facing \
  --user-gate-contracts-reviewed \
  --primary-user-surface browser \
  --surface-reconciliation-contract docs/SURFACE_RECONCILIATION.md \
  --full-user-e2e-contract docs/FULL_USER_E2E.md \
  ...
```

Supported primary surfaces are browser, CLI, desktop, mobile, mixed, or other. Browser/mixed products require actual-browser execution in the release profile. The two contract paths must already exist; adoption fails closed rather than inventing product-specific scenarios.

The audit also reports discovered build/lint/typecheck commands and candidate domains. Override them only when repository evidence supports a better mapping.

## Required adopted surfaces

A managed adopted repository contains:

```text
AGENTS.md
.engineering/project.yaml
.engineering/tests.yaml
.engineering/release.yaml
.github/ISSUE_TEMPLATE/ai-work-packet.md
.github/workflows/engineering-system.yml
```

The project profile records the Engineering System version and immutable canonical baseline SHA.

Adopted repositories may carry managed Engineering System helpers for deterministic contract checks. These repository copies are project tooling, not a separate implementation authority; normal repository work uses ordinary authenticated Git/GitHub operations, while high-risk production/destructive/credential/publication boundaries follow their specific security contracts.

Managed adoption installs `.engineering/requirements-engineering-system.txt` with exact PyYAML/jsonschema pins used by managed contract CLIs. Shared workflows install from that file. A direct CLI run in an environment missing those dependencies fails closed with `ENGINEERING_SYSTEM_DEPENDENCY_MISSING` and the exact pinned install command; managed helpers never auto-install packages.

Adopted `AGENTS.md` may route optional knowledge freshness through `python3 tools/knowledge-contract.py`. Bootstrap and managed upgrade install that helper and `schemas/knowledge-index.schema.json` when the paths are missing, so the instructed command exists in the adopted repository. A pre-existing different copy fails closed before bootstrap writes any files, and managed upgrade fails closed the same way. `.engineering/knowledge.yaml` stays optional and is never created or rewritten. Repositories whose `AGENTS.md` does not reference the helper remain valid without those files.

Adopted `AGENTS.md` may route optional runtime checks through `python3 tools/runtime-contract.py check`. Bootstrap and managed upgrade install that helper and `schemas/runtime-contract.schema.json` when the paths are missing. A pre-existing different copy fails closed before any adoption or upgrade writes. `.engineering/runtime.yaml` stays optional and is never created or rewritten. Health, smoke, and operational E2E commands remain in the project and release profiles.

The generated pull-request workflow calls the pinned enforcement-reconciliation workflow. If live GitHub rulesets are visible during adoption, `merge_gate_status` is detected automatically; an explicit value that contradicts observable GitHub enforcement is rejected.

Production-oriented adoption additionally requires:
- at least one repository runbook path
- a deterministic health command
- an operational E2E command and pass count
- a post-release public smoke command
- backup and restore-test commands when the project declares persistent state

Release automation is added when any release-contract command is configured. The generated release caller has separate `qualify` and `post-release` phases and is pinned to the same immutable Engineering System baseline.

## Test discovery rules

The adoption tool may auto-select a test command only when discovery is unambiguous.

Supported deterministic candidates include common Python, Node, Go, Rust, Maven, Gradle, and explicit repository test runners.

If multiple plausible commands exist or no safe command is found, adoption must stop for an explicit test command rather than inventing one.

Generated test metadata is conservative:

- changed source/test paths map to discovered domains rather than blindly forcing every path into `core`
- `--domain-test domain=command` may define truly domain-specific affected tests
- without domain-specific commands, one broad project-native test command may still cover all discovered domains and is reported as broad coverage
- discovered lint/typecheck/build commands become deterministic scenarios when safe
- a one-time `setup_command` may prepare dependencies before selected shared-CI scenarios
- cheap static PR guardrails remain separate
- ordinary PR adoption never turns a multi-hour release suite into a default PR gate

If the repository already has mature CI/runtime setup, prefer `ci_mode=native` unless the shared workflow is explicitly verified to provide equivalent environment setup.

## CI wiring

Managed adoption always wires adoption compliance on pull requests and immutable references to the canonical Engineering System baseline.

The project must select one CI mode after inventory:

- `shared` — use the Engineering System reusable affected-test workflow
- `native` — preserve an existing project-native CI workflow that already proves the affected-test invariant

If existing CI is detected, automatic mode fails closed until the agent explicitly chooses `--ci-mode shared` or `--ci-mode native`.

Native mode must record the specific workflow file(s) that own the affected-test invariant through `native_ci_workflows`; "some workflow exists" is not sufficient evidence. When several native workflows exist, adoption requires explicit `--native-ci-workflow` mapping.

Merge enforcement is recorded separately as `merge_gate_status: verified|advisory|unknown`. If the AI has GitHub ruleset/branch-protection visibility, it should verify required checks and record `verified`; otherwise it must not pretend that a workflow merely existing means merge is blocked.

Release preflight and release gate workflows are wired only when project-specific commands are explicitly known.

Do not duplicate a native gate that already proves the same invariant. In native mode, the generated Engineering System caller contains compliance only; the project-native workflow remains responsible for its mapped tests.

## Phase 4 — qualification

Adoption is not PASS because files exist.

At minimum verify:

1. required files are present
2. project/test/release metadata parses
3. Engineering System version/baseline identity is valid
4. session-continuity files are present
5. caller workflows reference the same immutable baseline
6. existing rule review was completed
7. affected-test command is real or the repository is explicitly classified as having no executable tests
8. generated workflow YAML parses
9. the cheapest project-native smoke/affected test is executed when practical
10. production/operations profile is explicitly resolved when deployment signals exist
11. native CI ownership is mapped to concrete workflow files when native mode is selected
12. merge-gate enforcement is reported as verified, advisory, or unknown rather than assumed

Run:

```bash
python tools/check-adoption.py --root /path/to/project
```

Then execute the repository's affected test/CI smoke.

Only after structural validation and the required smoke evidence succeed may the result be reported as:

```text
ENGINEERING_SYSTEM_ADOPTION=PASS
```

## Existing adopted repositories

Do not silently replace an older adoption.

For an upgrade:

1. audit current adoption and local overrides
2. compare the pinned version/baseline with the desired canonical version
3. preserve KEEP / KEEP_STRICTER project rules
4. migrate generated surfaces deliberately
5. rerun adoption qualification
6. keep the upgrade in a separate branch/PR from unrelated product work

For a supported managed baseline upgrade, use the deterministic helper:

```bash
python tools/upgrade-adoption.py --root /path/to/project --audit
```

Then apply only after required production/operations/release inputs are resolved:

```bash
python tools/upgrade-adoption.py \
  --root /path/to/project \
  --apply \
  --baseline-sha <canonical-sha>
```

If an existing user-facing adoption does not carry `contract_review_attestation_version: 1`, the upgrade treats its user-gate semantics as **unreviewed provenance even when the three semantic booleans already read `true`**. It fails closed before mutation. Review and update both repository-local user-gate contracts first, then rerun with `--user-gate-contracts-reviewed`; that reviewed migration writes the attestation. Existing explicit `false` or custom values are never overwritten by that acknowledgement.

The upgrade helper only rewrites known managed metadata/workflow surfaces and fails closed when it detects local/custom workflow changes. It does not rewrite Product Master/specification content or project-specific AI rules.

Managed upgrades also synchronize known managed Engineering System version and immutable baseline SHA declarations in `AGENTS.md` and `README.md` when those exact managed forms are present. Surrounding project-specific text is preserved. Ambiguous or custom declaration forms fail closed for manual review rather than broad replacement.

## Organization-wide rollout

Use the deterministic org rollout helper to inventory an organization, classify repositories, and optionally open isolated per-repository rollout branches/PRs:

```bash
python tools/org-rollout.py --org <github-org> --audit
python tools/org-rollout.py --org <github-org> --apply --baseline-sha <canonical-sha>
```

Default mode is audit/dry-run and always resolves/compares the immutable canonical baseline. For --apply --create-pr, first discover existing open Engineering System adoption/upgrade PRs. Block duplicate publication and report NEEDS_INPUT with the existing links. Failed, malformed or timed-out discovery fails closed per repository; no existing product PRs are closed or rewritten. Read-only audits prefer HTTPS clone URLs when present and may fall back to SSH after a bounded failure; write-mode rollout continues to prefer SSH. Both checkout paths use non-interactive, process-group-bounded clone execution: a failed or timed-out clone is an isolated per-repository `ERROR`, never an unbounded wait or global PASS. Archived repositories are reported as `SKIP_ARCHIVED` unless `--include-archived` is set. Apply mode reuses `tools/adopt.py` and `tools/upgrade-adoption.py`, never writes directly to default branches, and fails closed when adoption/upgrade inputs are ambiguous. A partial inventory must be reported as `ORG_ROLLOUT=PARTIAL` or `FAIL`, never as a global PASS. Per-repository checkout/clone failures are isolated as `ERROR`/`FAIL` results so the organization summary remains complete.

For a reviewed one-command apply, supply an optional versioned override manifest (`--override-manifest`) with repository-specific inputs that cannot be safely inferred (CI mode/native workflows, allow-no-tests, production/nonproduction, persistent-state, runbooks, health/backup/restore/release/E2E/smoke commands, and explicit exclusions). For a user-facing repository, set `user_gate_contracts_reviewed: true` only inside that repository's own override and only after its two local user-gate contracts have been explicitly reviewed/migrated. This key is forbidden under manifest `defaults`, and when present it must be a literal YAML/JSON boolean; strings such as `"true"` or `"false"` are rejected. The organization rollout passes the repository-scoped acknowledgement through but never infers it. Missing required inputs still fail closed per repository.

Example override manifest:

```yaml
version: 1
defaults:
  ack_rule_review: true
  ci_mode: shared
repositories:
  example/skip-me:
    exclude: true
  example/needs-inputs:
    allow_no_tests: true
    operations_mode: nonproduction
```

## Security profile audit

Repository security-profile classification is a separate read-only audit. Run it from a canonical Engineering System checkout with `python3 tools/security-profile.py`. It does not change ordinary adoption failure semantics and must not be required for `ENGINEERING_SYSTEM_ADOPTION=PASS`.

Missing GitHub-native controls, including CodeQL, do not by themselves fail adoption. Empty and pre-product repositories report `DEFERRED` security controls instead of a fabricated pass. The auditor does not enable security settings, rewrite workflows, or roll controls out to an organization.

## Fail-closed cases

Stop and report the smallest missing decision when:

- target repository is ambiguous
- the worktree is dirty and adoption would risk unrelated work
- existing rules have not been classified
- test command discovery is ambiguous
- a required release command is unknown
- existing generated surfaces would need destructive overwrite
- canonical baseline SHA cannot be resolved
- adoption would duplicate an equivalent native gate without a mapping decision

## Definition of adopted

A repository is adopted when:

- the canonical Engineering System is pinned by version and immutable baseline
- repository entrypoints and session continuity are installed
- project-specific invariants are preserved
- affected tests and compliance checks are wired
- release gates are wired when applicable
- deterministic adoption validation passes
- no required gate is claimed from unexecuted or different-HEAD evidence

The target is automatic preparation with explicit fail-closed boundaries, not blind automation.

## Legacy governance bridge and truthful completion

When the actual base-owned verifier uses migration contract v1, root changes must increment policy_epoch by exactly one. The managed helper emits ADOPTION_UPGRADE=INTERMEDIATE / ADOPTION_MIGRATION_STAGE=LEGACY_BRIDGE, not current-policy completion. Validate the bridge with the original base's verifier and land it first. Then, in a separate PR whose base already owns the v2 verifier, rerun the same-baseline upgrade and require current-policy validation. Do not combine both stages in one PR or relax the old verifier. A second apply against an uncommitted bridge is rejected even with --allow-dirty.

A baseline/freshness check and an old-to-new migration check prove different facts. Neither a current checker nor a recently merged PR retrospectively proves a historical transition complied. Preserve discrepancies in the existing workstream, verify subsequent changes from the real current base, and do not downgrade production safety or rewrite historical evidence to obtain PASS.

When upgrading a root-of-trust managed surface in an isolated PR candidate,
start from the **actual target PR base** rather than an intermediate commit in
that PR. `upgrade-adoption.py --apply` checks the local `origin/HEAD` (or
discoverable `origin/main` / `origin/master`) before writing a new root
migration receipt. If it differs from the current target HEAD, the operation
fails closed without minting a false `base_sha`; instead, reconcile the
existing PR's migration receipt against the **authenticated GitHub PR base**
and run the original base-owned governance-floor. The local remote-tracking
ref is not GitHub PR authentication or merge authority. Repeatedly applying
the upgrade from an in-progress PR branch is not a safe migration strategy.
For repositories without a discoverable remote default, the base-owned CI
remains mandatory and external PR base verification cannot be inferred.


Instruction cleanup also needs propagation evidence: a template edit alone is not rollout. The helper may replace a complete byte-identical prior managed template block while preserving added product sections, or synchronize recognized policy lines. Customized user-gate/next-chat wording requires review instead of silent deletion. Check the resulting AGENTS.md and preserve stricter local constraints.
