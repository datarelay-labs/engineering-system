# Autonomous real-product E2E — proposed user acceptance migration

Status: **candidate implementation for review, not current main release policy**. Workstream #317.
The existing USER_ACCEPTANCE v2, security boundaries and release authority
remain in effect until an explicitly reviewed migration is merged and adopted.
This proposal does not ask a CI worker to impersonate a human or mint a trusted
user-gate PASS.

## Objective

Automate repeatable real-user missions, not model-generated narratives. Keep
AI discovery for unknown workflows, independent expectations, failures and
gaps. Prefer product-native Playwright, CLI, MCP and existing CI. Do not build
a new runner platform or management service.

## Proposed execution semantics

- Keep Surface Reconciliation's feature-first, black-box discovery and
  independent audit. Reuse stable automated observations as evidence; explore
  new or materially changed UX directly.
- Add an explicit `AUTOMATED_USER_E2E` execution mode for reviewed, repeatable
  Full User E2E missions. It may be mixed with direct acting-user observations
  in a full run; never label scripted execution as AI_DIRECT or HUMAN_OWNER.
  The selected runtime remains final auditor. Uncovered mandatory missions
  require actual direct execution or remain BLOCKED.
- Before execution, read the complete committed product contract and freeze
  the applicable inventory and expectations from requirements, not from the
  implementation or the just-produced test report. The independently reviewed
  inventory maps stable mission ID to exact native test identity, persona,
  expected public actions and actual observable effects. Existing catalog and
  test config are sufficient; no new duplicate catalog is required.
- Run on a clean exact candidate build in an isolated, disposable nonproduction
  environment, through the product's supported public browser/CLI/MCP surface.
  Test doubles may support external services when the contract labels that
  limit; they cannot replace the real product, claimed target integration,
  runtime effect, or independent outcome oracle.
- Assert actual persisted/output/receiver effects, negative paths, failure
  recovery and cleanup as required by the mission. UI success text, mocked
  responses, static DOM and unit tests cannot substitute for actual effects.
  Retain candidate and build identity, frozen inventory, report, independent
  output/readback, result, cleanup and artifact digests. Audit the original
  CI run/artifacts or observed local execution; a self-authored receipt or
  checker output alone is not trusted provenance.
- No required skip, partial, blocked, unresolved failure, expected failure
  masquerading as success, or hidden flaky retry. Require all applicable
  missions and real effects at 100% for release, even if automation coverage
  itself is below 100%. Keep exact same-HEAD closure, affected convergence,
  then one fresh complete confirmation. Do not restart full regression after
  every fix or rerun already valid unchanged evidence.
- A test repair may repair a locator, synchronization or fixture issue; it
  must not silently change expected behavior, skip a scenario, relax an
  assertion, substitute a mock, or accept a product regression. Review changed
  expectations against committed requirements; product failures are fixed in
  product code and added to regression assets. Preserve failed-run traces.

## Minimal execution recipe (no new orchestration platform)

Use the current repository-native test entry point and existing test/release
profile. One command or a small native CI sequence should build/install,
provision isolated dependencies and namespaced users, run public-surface
missions, assert independent outcomes, stop run-owned resources and emit
evidence. Pin dependency lock and real runtime/build. Use existing local
configuration and workflow rather than installing untrusted PR code on a
shared development/production runner.

- Web: Playwright Test, real Chromium, role/label/test-id selectors, fresh
  browser contexts, independent DB/receiver state, native JSON report and
  failure trace. `failOnFlakyTests` and `forbidOnly` where available; shard only
  independent lanes. Start from product's current Playwright version/lock.
- CLI/MCP: actual installed candidate, real public client/transport, separate
  test actors, run-owned hosts/resources, stdout/exit plus readback.
- Environment: existing Compose/Testcontainers/disposable VM, real test DB,
  isolated SMTP/receiver, network fault fixture as applicable. No credentials
  or customer data in Git or public artifacts. No runtime, credential,
  permission, production or release changes by test orchestration.

Run affected scenarios on changes, native full regression after integration
or candidate freeze as appropriate, and expensive cross-platform/fault tests
on the existing release/nightly lane. Do not duplicate equivalent CI.

## AI test authoring

Playwright Test Agents (https://playwright.dev/docs/test-agents) provides
Planner, Generator and Healer definitions. Use these where supported by the
explicitly selected runtime and pinned product dependency. Its
`init-agents` client-loop options do not justify switching runtimes.
For ChatGPT Chat, use the existing optional CLI/MCP and the same
plan -> generate -> run -> inspect -> fix pattern. Store reviewed test source
in product Git, not in an agent's memory. The repeatable test run has no model
dependency. Use exploratory agents only for additional yield, not as a
mandatory step before each repeat.

## Optional native report consistency check

`adapters/ai-qa/browser-toolchain/check-playwright-report.py` compares native
Playwright JSON report identities to a pre-frozen product-owned required list.
It also checks every attempt and summary, including split reports. It emits
only counts/digests and does not grant gate or release authority. Products
with equivalent stronger native verification (such as Parser Studio) should
reuse it rather than duplicate checks.

The inventory format is version 1, with required entries containing relative
spec file, ordered describe/test title list, and project name. Freeze and
review it before the run; never derive required coverage from the run output.
Invoke the checker with `--inventory <file> --report <report.json>`; repeat
`--report` for distinct shards, not for successive independent runs.
A whole-catalog report and a selected-mission report need different explicit
inventories. Run native command exit checks and independent output checks too.

## Adoption and completion

1. Reuse product-native CI and identify gaps before creating any new test
   infrastructure. Parser Studio already implements full six-shard Chromium,
   same-HEAD backend/Multi-Pass and native downloaded-artifact qualification.
2. Qualify the repeatable path on two isolated runs and verify actual outputs
   and target CI separately. See the 2026-12-01 pilot.
3. Coordinate the candidate policy/schema changes with existing PRs #319, #332 and #335 before merge and managed adoption. Existing direct mode remains the default; the optional mode is never enabled by automatic adoption.
   The structural validator must never authenticate a submitted claim; retain
   existing release authorization and stronger local contracts.
4. Product-owned adoption: Control real receiver and failure/recovery, Grant
   separate actor/mail/PIN lifecycle, Link actual CLI/MCP/platform/upgrade,
   Foundation reusable authentication/authorization and consumer integration,
   ISOC MCP actual login/session/role transport. Retired Atlas excluded.
   No competing product worktree or unapproved product release.
5. Baseline and compare mandatory automation coverage, real-effect coverage,
   first-attempt/flake rates, elapsed runtime, AI/human interventions and
   defect yield. Initial directional targets: 95% repeatable automation, 100%
   critical real-effect verification; reduction targets require an observed
   comparable baseline and are not claims of achieved improvement.
