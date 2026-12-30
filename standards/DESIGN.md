# Design Standard

## Purpose

Design is a lightweight gate between requirements/decisions and implementation. It prevents coding agents from inventing architecture, public contracts, persistence changes, security boundaries, or operational behavior while still avoiding heavyweight project-charter/WBS process.

The default is **minimum sufficient design**, not a mandatory long document. For material work, express the intended user outcome, not a list of agent steps; derive implementation details from the smallest relevant canonical context. Ask only for decisions that materially change scope, behavior, or an existing approval boundary under the design review trigger. Do not target an arbitrary confidence percentage or impose a question quota. Translate subjective quality requests into observable acceptance criteria, using a runnable reference where it materially reduces ambiguity.

For a concise, on-demand application of these existing requirements, see [Design Principles](../docs/agent-workflow/DESIGN_PRINCIPLES.md) and [Project Goals](../docs/agent-workflow/PROJECT_GOALS.md). They do not add a mandatory document or review gate.

## Minimal design gate

Before implementing a FEATURE, material REFACTOR, SECURITY change, public-contract change, persistence/schema change, or operational behavior change, establish:

1. **Goal** — the user/system outcome.
2. **Non-goals** — what is intentionally outside this change.
3. **Affected public contract** — API, CLI, config, installer, data format, integration, UX, or compatibility surface.
4. **State / migration impact** — persisted state, schema, upgrade, rollback, irreversibility.
5. **Security / operations impact** — trust boundaries, privileges, secrets, health, recovery, deployment.
6. **Architecture boundary** — components/interfaces that may change and those that must remain stable.
7. **Acceptance / regression criteria** — observable behavior and the tests/evidence that will prove it.

For a small local bug fix or documentation-only change, these items may be implicit if the affected contract and regression are already obvious from existing canonical artifacts.

## Language selection and resource efficiency (Rust preferred)

Select the implementation language per component **before** material implementation, not by agent convenience or the language of adjacent code. Prefer Rust for new or materially redesigned production components where throughput, latency/tail latency, CPU, memory, concurrency, startup time, or deployment footprint is a material requirement. Typical candidates are network/packet and protocol processing, streaming ingestion/parsing, event pipelines, high-volume serialization, long-running agents/daemons, resource-constrained services, and measured hot paths.

- For these components, Rust is the default candidate, not a blanket mandate. A different language (including an existing performant Go/C/C++ implementation or a native-backed Python library) is acceptable when compatibility, ecosystem, measured resource budgets, operational simplicity, or total lifecycle cost justify it. Record a concise rationale in the existing design/ADR/Work Packet before production implementation. Do not select Python merely for rapid initial coding with an assumed later rewrite.
- Python remains appropriate for orchestration, CI/test automation, one-off scripts, research/prototypes, ML ecosystems, and I/O-bound glue when resource requirements are met. Clearly distinguish disposable prototypes from production components. UI and ordinary application/control-plane code may retain the project's appropriate stack.
- Establish representative workload and component-specific acceptance budgets where performance is material: throughput, p95/p99 latency where applicable, peak/steady RSS, CPU, concurrency and/or footprint. Use existing measurements, representative benchmarks or a bounded comparative spike when evidence is missing. Validate the selected implementation against the applicable budgets; report actual results and avoid speculative claims that any language is automatically faster.
- For existing components, profile first; prioritize evidence-backed bottlenecks and lifecycle cost. Prefer coherent component boundaries and a maintainable integration (service, process, library or native extension as appropriate). Preserve public contracts, security, data semantics, packaging, testing, upgrade and rollback. Do not rewrite healthy code solely because of language preference or introduce unnecessary cross-language boundaries.
- For Rust components, prefer safe Rust; review and justify any necessary unsafe code/FFI and cover relevant invariants. Reuse established project toolchains and affected tests; add representative performance/regression evidence at meaningful integration points, not a universal expensive benchmark gate.

Keep the decision proportional to risk; no new mandatory standalone document or generic approval ceremony is required. Existing stricter product constraints and explicit owner choices prevail.

## Where design state lives

Do not create a new permanent design document for every task.

Use the smallest durable destination that fits the decision:

- existing product/specification artifact for intended product behavior
- ADR for durable expensive-to-reverse architecture/security/persistence/public-contract decisions
- AI Work Packet for temporary current implementation coordination
- test invariant/regression for executable behavior
- runbook for operational procedure

Discussion that is not yet accepted remains discussion and must not be promoted automatically to canonical design.

## Research / discovery to design handoff

External research, competitor/vendor comparison, standards review, or exploratory discovery is not mandatory ceremony. Use it only when current repository evidence is insufficient or a material architecture/product/dependency decision benefits from outside evidence. For an existing skill or workflow, a bounded comparison with relevant upstream implementations can expose reusable techniques; compare observed capability, integration cost, evidence and licensing rather than stars or marketing claims. Select only useful practices under the existing provenance and authority rules; no new mandatory tool, agent, or review loop follows from the comparison.

When such research materially shapes the intended solution and the owner accepts the direction or says to proceed/continue, do not leave the result only in chat, memory, or a derived-context adapter. Before implementation:

1. Distill only the accepted conclusions, constraints, rejected alternatives that matter, and migration/compatibility implications.
2. Persist them in the **smallest canonical artifact** that fits: existing spec/charter/roadmap, ADR for durable expensive-to-reverse architecture, contract/schema for executable public behavior, or Work Packet for temporary execution state.
3. Update the active Work Packet/roadmap so `Next Action` implements that accepted design.
4. Continue directly into implementation and deterministic validation in the same workstream when no genuine unresolved owner decision, approval, credential, destructive/production boundary, or breaking-choice ambiguity remains. Do not ask for a second generic implementation confirmation merely because the preceding phase was research or documentation.

An optional derived-context adapter may retain bounded rationale/history for JIT retrieval, but it is non-authoritative. Git/GitHub canonical artifacts and executable contracts remain the implementation authority.

For research that yields no accepted design change, record at most the bounded finding needed for future context; do not create durable documents merely to prove that research occurred.

## Design review trigger

Stop implementation and ask for the minimum missing decision when:

- Goal or non-goals are materially ambiguous.
- Two plausible designs change public behavior differently.
- A breaking compatibility decision is required.
- Data loss, irreversible migration, or new privileged/security behavior is possible.
- Production rollout/rollback behavior cannot be inferred safely.
- The change would create a new architectural subsystem or durable dependency without an accepted boundary.

Do not ask for owner input when existing canonical product/specification artifacts already resolve the decision.

## Design-to-development handoff

Implementation begins only after the minimal design gate is resolved.

The coding agent should then:

```text
design gate
 -> identify affected domains
 -> inspect implementation/tests
 -> implement the complete functional scope of a coherent batch (smallest correct changes)
 -> affected deterministic tests and integration validation
 -> measured tuning when applicable, with affected revalidation
 -> wider qualification by risk
```

Do not defer language selection, resource budgets or material architectural choices to tuning. Keep only necessary build, integration, critical-correctness and safety checks during implementation; dedicated tests and tuning follow functional completion under `TESTING.md`. Mandatory gates remain unchanged.

If implementation reveals that an accepted design assumption was wrong, stop, update the design decision, and then continue. Do not silently reshape the product during coding.

## Definition of sufficient design

Design is sufficient when another engineer or AI agent can state:

- what outcome is being built
- what is not being built
- which contracts/state/boundaries can change
- which compatibility/security/operational constraints apply
- how correctness will be demonstrated

Anything beyond that is optional unless project risk requires it.

## Specification reconciliation pilot (opt-in until product validation)

For material requirement or public-contract changes, resolve the current authoritative
specification and acceptance criteria **before** implementation. Reconcile affected
active documents in the same change; archive obsolete decisions rather than layering
contradictory instructions. Work Packets coordinate execution, not product specification.
Never change approved intent just to make current code/tests pass. Resolve material
ambiguity under the existing design review trigger.

The bounded pilot `tools/specification_contract.py` reads a repository-local JSON
inventory (default `.engineering/specification.json`). For declared spec files record
status (active, historical, or mixed pending reconciliation) and SHA-256. For each
requirement record a stable ID, state (planned, implemented, retired), source marker,
and implementation/test file-and-marker references. Implemented requires both trace
types; retired must not carry live traces. Mixed documents fail until reconciled.
Executable examples are in `tools/test_specification_contract.py`.

Version 2 additionally declares a bounded inventory glob list. Classify every
matched file as active, historical or supporting; a mixed file remains a
failure. In active specifications tag each independently tracked requirement
with an HTML comment of the form <!-- requirement: PS-001 --> directly before
its normative text. The manifest must trace every declared tag exactly once,
and its source text must be unique in the associated section. This detects an
omitted trace even when a document hash is refreshed. Scope boundaries and
unmarked semantic requirements still require independent review; an empty or
narrowed inventory must never be reported as whole-product coverage.

Run `python3 tools/specification_contract.py --root .` for affected spec changes.
For a repository with an already reviewed manifest, add `--base <exact reviewed commit SHA>`
to compare the current inventory against the approved Git baseline. A previously live
requirement cannot silently disappear when its tag and digest are changed together;
explicit retirement retains its stable ID. Changes to authority, traces, document
classification, scope and states are reported for review, not automatically approved.
This does not prove semantics or identify untracked requirements. Omit the base option
for initial adoption when there is no prior reviewed manifest.

Use `--requirement <ID>` to find the existing authoritative text, implementation and
test markers without a separate Feature Map or hand-maintained catalog. For actual
verification, reuse the repository's existing public-surface authority, test scenarios
and optional runtime contract; no new universal launch or browser framework is required.

Review intent and impact before refreshing a digest. Run referenced tests and existing
affected/public-surface checks separately. Use `--require-implemented` only for an
explicitly scoped all-implemented inventory, not a roadmap with planned future features.

Structural PASS proves recorded inventory, hashes and markers are consistent, **not**
completeness, semantic consistency, test assertions, executed results or release readiness.
Use existing AI_QA requirements-first independent oracles and TESTING parity checks.
Reuse existing tests for small fixes with unambiguous contracts; no mandatory new
document or duplicate WBS. No blanket mandatory rollout without product-owned evidence of real drift
detection and correction.
