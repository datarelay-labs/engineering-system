# Testing Standard

## Goal

Most defects should be discovered close to the change that introduced them. Expensive full-suite and operational E2E validation are release proofs, not the first place ordinary defects are found.

When development or tests are AI-generated, include requirements-first independent QA, known-fault blind benchmarking, property/metamorphic checks and/or mutation testing when risk warrants it, following [AI_QA.md](AI_QA.md). Such tests find gaps in developer-authored assertions; they never bypass or impersonate the human-equivalent user gates below.

## Implementation-first execution sequence

For planned feature development, finish the functional scope of a coherent roadmap milestone or implementation batch in dependency order before its dedicated validation and tuning phase. The batch is bounded by coupling, risk and integration boundaries, not by individual files or arbitrary micro-steps. Do not repeatedly stop implementation for broad regression, E2E, CI or speculative optimization. Tests and fixtures may be prepared alongside code; run only the minimal build, smoke, contract or focused checks necessary to unblock safe integration, establish critical correctness, reproduce a defect or satisfy an existing mandatory gate. Do not suppress CI triggers, bypass required tests or merge unverified changes.

```text
functional implementation complete (not yet qualified)
 -> affected deterministic tests and integration validation
 -> fix findings and targeted reruns
 -> representative performance baseline / profiling
 -> evidence-driven tuning if needed + affected revalidation
 -> final broad confirmation on converged candidate as applicable
```

Performance-sensitive architecture and language selection remain design-time decisions. If a fundamental feasibility, safety or dependency question must be settled early, perform a bounded check rather than defer it. Required bug-fix reproduction, security verification, user acceptance, exact-candidate CI and release gates retain their existing semantics. Record implementation and qualification separately; no feature is done solely because its code exists. Existing narrower gates and explicit owner instructions take precedence.

## Native-first development and test environment

Use the existing owner-approved native runtime, host, dependencies, project test commands and real target surface. Prefer ordinary processes, project-native dependency environments, temporary test directories and existing approved lab/VM resources; do not introduce a new environment merely for agent convenience. An AI MUST NOT install, enable or configure a container runtime/orchestrator (Docker, Podman, containerd, Compose, Kubernetes or equivalent), download/build images, create/start containers or clusters, add Dockerfiles/Compose/Kubernetes manifests or Testcontainers dependencies, or add/replace CI or test execution with container workflows unless explicitly authorized by the owner for that scope or explicitly required by a current owner-approved product contract. This applies equally to local machines, remote development hosts, temporary tests, E2E, benchmarking, CI configuration and deployment. An already installed runtime or existing image is not authorization; a previously approved container workflow may run unchanged within its documented scope. Generic implementation/test/continue instructions, isolation convenience, reproducibility, or missing dependencies do not grant authority. Do not use an unapproved container as a fallback for a failing native test or as evidence of native-target compatibility.

When a required scenario cannot run natively, first check existing approved native commands/resources. If containerization is genuinely necessary, identify the specific environment, purpose, reason native execution is inadequate, expected resource/network/storage impact, and lifecycle/cleanup plan; obtain explicit owner approval before the container action. Record any missing validation truthfully, continue independent authorized work, and preserve existing containers, volumes, images and services; cleanup/uninstallation is a separate authorized operation. Existing explicitly approved container-based product requirements and mandatory CI gates must not be silently disabled or replaced. Ordinary native work and existing approved workflows need no additional approval ceremony.

## Levels

- L0 Static / Contract
- L1 Unit
- L2 Component
- L3 Feature
- L4 Integration
- L5 Human UX
- L6 Lifecycle / Platform
- L7 Performance / Resilience
- L8 Operational E2E

## Change impact

```text
git diff
  -> changed paths
  -> affected domains
  -> selected scenarios
  -> execute cheapest relevant tests first
```

Deterministic CI must not depend on AI inference for test selection.

### Path mapping

`.engineering/tests.yaml` maps changed paths to domains. Scenarios declare domains and triggers.

A manifest may define a top-level `setup_command` for deterministic CI dependency/bootstrap preparation. The shared affected-test workflow runs it once, and only when one or more scenarios were selected. Keep scenario `command` focused on the actual test invariant.

For a PR:
- scenarios tagged `pr` are cheap global guardrails and always run
- scenarios tagged `affected` run when their domains intersect changed-path domains
- a path rule may also declare `invalidates: [SCENARIO-ID, ...]` for a non-local closure dependency; those target scenarios run even when their domains do not intersect, and each target must itself declare the `affected` trigger
- unmatched changed paths widen selection conservatively rather than silently skipping validation

### Change closure and direct invalidation

Domains express **behavioral ownership**. Direct invalidation expresses a different relation: changing one file can make another representation or derived artifact stale even when both belong to different domains.

Use `paths.<pattern>.invalidates` for deterministic non-local closure edges such as:

- a public-surface authority changing and therefore invalidating CLI/API/UI help, menus, generated docs, SDKs, or parity checks;
- source/test/release-input changes invalidating generated bundles, checksums, SBOM inputs, provenance, or release manifests;
- a schema/catalog change invalidating a generated fixture or contract snapshot.

The invalidated scenario is a **verification oracle**, not an auto-fix hook. Ordinary PR CI should fail when generated/derived state is stale; it must not silently rewrite the repository to make itself green. Refresh/regeneration happens during implementation, then the verification scenario proves closure.

Keep invalidation edges sparse and intentional. Do not use them as a second domain graph or point them at expensive release-only qualification. Targets must declare `affected` and should normally be cheap or medium closure checks.

Ordinary PR validation must not duplicate the same native workflow through overlapping push+pull_request, and expensive release_gate scenarios must not be default affected/pr work or be invoked unconditionally by ordinary PR jobs; an expensive release-gate command must not be directly executed by an unconditional ordinary-PR job.

A project may keep its native affected-test selector; shared tooling must not duplicate it if both prove the same invariant.

### Domain quality

Affected-test economics depend on meaningful domains. Adoption should avoid mapping every complex repository path to a single `core` domain when clear component boundaries exist.

Prefer conservative mappings:
- top-level product components may become separate domains when the repository layout makes the boundary clear
- shared source/test paths may widen to multiple domains rather than incorrectly narrowing coverage
- domain-specific test commands should be recorded when they exist
- if only one broad project test command exists, it may cover all discovered domains, but that broad scope should be explicit rather than pretending to be fine-grained

### Build / lint / typecheck

Existing project-native build, lint, and typecheck commands are deterministic quality signals and may be represented as scenarios. Adoption may auto-wire them only when the repository already declares an unambiguous command (for example a package-manager script or Makefile target). Do not invent new linters/typecheckers merely to satisfy the Engineering System.

## Trigger semantics

- `affected`: selected when mapped domains are affected
- `pr`: cheap global PR guardrail only
- `preflight`: fast release-blocker check that must complete before expensive qualification
- `nightly`: optional broader recurring validation
- `rc`: release-candidate qualification
- `release`: exact-candidate release gate
- `post-release`: public/stable smoke or monitoring validation

Do not tag a multi-hour full suite as `pr` merely because it is deterministic.

## Regression policy

For a real bug, use a two-phase strategy:

```text
CONVERGENCE
reproduce FAIL -> retain/add regression -> fix/coherent batch -> focused regression PASS -> affected/invalidated tests PASS -> repeat until affected findings are clean

CONFIRMATION
affected convergence clean -> broad/full regression once at the integration/qualification boundary
```

Do not restart a long full suite after every individual fix. Unchanged domains are not retested during convergence unless path/domain/invalidation evidence, shared-state coupling, uncertainty, or change risk says they may be affected. If affected mapping is incomplete or a failure is cross-cutting, widen conservatively.

Do not start a long full suite while a known blocking deterministic regression remains unresolved.

## Scenario metadata

Important scenarios should have stable IDs plus level, domains, triggers, platforms, invariants, origin, command, and release-gate metadata.

## Human UX

Test help/navigation, wizard inputs, invalid input recovery, copy/paste, wrong context, cancellation/EOF/Ctrl+C, generated remediation commands, and cross-output consistency. Run affected UX tests during development and broader UX qualification near release.

### Public-surface authority and parity

When one user-visible contract is represented in several places, the project must avoid independent hand-maintained truth.

Examples include:

- CLI catalog / grammar / help / completion / menu / documentation;
- API schema / router / SDK / examples / reference docs;
- UI route model / navigation / permissions / user help;
- configuration schema / generated samples / validation docs.

The project chooses the authority that fits its architecture; Engineering System does not impose a universal catalog format. Secondary representations must either be generated from that authority or have a deterministic parity check that fails when they drift. The canonical product/specification still defines intended behavior, while actual code/artifact/tested behavior remains the observed implementation truth.

For a structured public surface, add a cheap/medium affected scenario that proves the applicable parity/derivation invariant. When changes span domains, use direct invalidation edges so the closure scenario cannot be skipped.

### Surface Delta Reconciliation — development / PR gate

Do not wait until release to discover ordinary public-surface workflow drift.

For a user-facing change that adds or materially changes a capability, command, API action, UI control, configuration path, installer flow, or generated user guidance, perform a **bounded Surface Delta Reconciliation** for the changed slice during development/PR:

```text
changed feature
 -> current public discovery surface
 -> primary happy-path action or syntax
 -> inspect/show/readback
 -> misuse / wrong-context / error guidance
 -> edit/disable/delete/recovery semantics when applicable
 -> cross-output terminology/parity
```

This is L5 human-UX/change-closure evidence for the affected slice, not the exhaustive release gate. It may be represented as a stable `affected` scenario (normally cheap/medium) plus direct invalidation from all representations of that surface. The implementing agent, whichever runtime it is, should directly exercise the applicable public surface when human-equivalent interaction is available; deterministic tests remain supporting evidence.

A clean Surface Delta Reconciliation does **not** satisfy or reduce the mandatory release Surface Reconciliation scope. The release gate still reruns the complete product surface on the exact candidate HEAD.

### Human-equivalent user-surface release tests — mandatory for user-facing products

Deterministic unit/component/API/matrix tests are necessary but do not reproduce the user's complete environment, discoverability, action sequence, state transitions, cross-surface continuity, realistic mistakes, failure diagnosis/recovery, and final user-visible outcome. They therefore cannot be the only release evidence for a user-facing product.

A user-facing release MUST use the human-equivalent gates as the semantic defect-discovery stages **before final exact-head CI and release-integrity qualification**:

```text
fast release preflight
 -> Surface Reconciliation discovery/remediation/rerun until clean
 -> Full User E2E discovery/remediation/rerun until clean
 -> rerun Surface Reconciliation when E2E fixes changed the public surface
 -> both user gates PASS on the same exact HEAD
 -> candidate freeze
 -> release-specific upgrade/platform/performance qualification
 -> final exact-head automated CI
 -> release integrity / final audit
 -> owner acceptance / release authorization
 -> stable publication
 -> post-release public smoke
```

Before either user gate starts, read the repository-local canonical gate contract **in full** and bind the run to that contract; a wrapper/script/harness/CI-first substitute is invalid primary user evidence. Explicitly opted-in native Full User E2E automation runs only after that contract review and is not persona substitution. Each discovery pass continues every safe independent scenario/journey after findings to maximize defect discovery. Freeze the complete finding set and finish the gate's final report/readback/offboarding. Then remediate the findings as one or more coherent bounded batches and use only the affected scenario/journey plus required invalidation/parity checks to prove each batch. Do **not** restart the complete gate after every individual fix or retest untouched journeys merely because source changed. Once every frozen actionable finding is targeted-clean and no affected validation exposes a new blocker, start one brand-new **complete confirmation run** with a new run identity. Targeted/affected reruns are regression evidence only and cannot themselves close the gate; the complete confirmation run proves that untouched areas did not regress. If that confirmation run discovers new findings, freeze that new set, return to targeted convergence, and then run one new complete confirmation again. Repeat with no fixed pass ceiling until the latest complete run is clean. Project-specific release contracts may require additional clean repeat passes. Do not interleave each finding fix with remote CI.

**Surface Reconciliation** exhaustively maps current product capability -> public user surface/control -> real scenario. It is breadth-first and checks discoverability, visible controls/actions, state-specific surfaces, terminology, error/recovery guidance, persistence/effective state, destructive safety, and cleanup.

**Full User E2E** is depth-first. It executes complete realistic user missions through the real primary product surface, proves actual outcomes, injects realistic mistakes/failures, performs user-visible diagnosis and recovery, exercises live edits/destructive lifecycle, and verifies cleanup/orphan truth.

Both gates:
- are finally audited by **the runtime selected by the current execution profile**; direct persona execution remains the default, with the explicit authenticated human-owner mode and reviewed native automated Full User E2E exception defined in USER_ACCEPTANCE.md;
- run on the same exact candidate HEAD;
- are independently required and never substitute for each other;
- require zero mandatory FAIL/PARTIAL/BLOCKED for release PASS;
- may reuse machine evidence for verification; only the explicit automated Full User E2E mode permits reviewed actual public-surface native execution instead of direct repeated actions;
- forbid a coding agent, alternate model, wrapper, scripted scenario replay, test harness, or CI job from impersonating the acting user or declaring the gate PASS;
- must continue safe independent scenarios after a failure so one defect does not hide others;
- freeze the complete finding set before batched remediation;
- must retain machine-readable ledger-derived run/evidence identity in the active release Work Packet.

If a mandatory direct user action or reviewed automated real-surface mission cannot execute because the real environment or required interaction capability is unavailable, that scenario is BLOCKED; do not delegate it merely to manufacture PASS.

For browser products, the permitted acting user or opted-in native automated runner MUST perform the user action through an actual Chromium/Chrome browser process. Playwright or an equivalent browser driver is allowed for AI_DIRECT and native automated missions; it cannot replace a human owner's physical actions. Headless Chromium/Chrome still counts as a real browser. jsdom/component tests, static DOM inspection, API-only flows, and CI contract checks do not count as execution PASS.

For CLI/desktop/mobile products, use the actual supported public primary interface with the same human-equivalent principle in each permitted execution mode. See `standards/USER_ACCEPTANCE.md` for the portable gate semantics and evidence contract.

## Performance/resilience

```text
steady state -> baseline -> workload -> concurrent/mixed load -> controlled fault -> recovery -> verify steady state
```

Run these when the change touches performance/resilience boundaries or at the release-candidate gate.

## Default execution ladder

- development: minimal necessary checks while implementing; affected L0-L5 at the coherent functional batch boundary (earlier only when justified as above)
- PR: affected scenarios + cheap `pr` guardrails
- optional nightly: broader deterministic/integration
- release closure discovery: complete breadth-first Feature/Scenario discovery -> final report/offboard -> targeted affected remediation/reruns until frozen findings are clean -> one brand-new complete confirmation run -> repeat by finding batch until clean
- release user validation: complete Full User E2E discovery -> final report/offboard -> targeted affected journey remediation/reruns until frozen findings are clean -> one brand-new complete confirmation run -> repeat by finding batch until clean
- release-specific qualification: upgrade/migration/platform/performance as applicable
- final release candidate: one exact-head automated deterministic/platform CI qualification
- integrity: artifact/hash/SBOM/provenance/manifest/attestation after final CI
- stable release: final exact-candidate audit, authorization, publication, then public smoke

A failure at an earlier mandatory level blocks starting downstream expensive qualification until the failure is resolved or explicitly classified as non-blocking.
