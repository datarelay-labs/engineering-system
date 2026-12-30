# Design Principles — decision lens

This is a concise application guide, not a new normative standard, Skill installation, or authority to change a product. Read the target repository's `AGENTS.md` and pinned engineering metadata first. The existing [CORE](../../standards/CORE.md), [DESIGN](../../standards/DESIGN.md), [SECURITY](../../standards/SECURITY.md) and project contracts govern. Load this guide on demand when a material decision needs clarification.

## Decision rules

| Question | Default decision |
|---|---|
| Is this an accepted product outcome or simply a new idea? | Implement accepted scope. Record and defer new scope unless authorized. Do not copy competitors' entire feature sets. |
| Is advice or a fix addressing the underlying failure? | Reproduce/trace the root cause, preserve invariants, and use the smallest coherent solution that removes it. No cosmetic or test-only workaround. |
| Is there a faster way to deliver safely? | Reuse proven code and native tooling; finish a coherent functional batch, run affected tests, then integrate and run the broad required gates once on the converged candidate. |
| Is performance a real requirement? | Profile first, choose language by measured needs; follow Rust preference in DESIGN for material hot paths. Preserve correctness, safety, existing UX and recovery. |
| Will one user's workload or policy change harm another? | Explicitly verify authorization, fair resource accounting, revocation, isolation and observable degradation/recovery within supported topology. |
| Is a subjective UX request clear enough? | Translate to a runnable reference, visible layout/interaction rules and real user acceptance. Do not equate a generated mockup with implementation. |
| Does the decision require new authority? | Verify the current owner-approved scope. Ask once only for genuinely consequential unresolved choices; no confidence quota. |
| Are we finished? | Completion is defined by the accepted outcome and exact-candidate evidence, not number of changes, tests, pages or PRs. See [Project Goals](PROJECT_GOALS.md) and [Empirical Research](EMPIRICAL_RESEARCH.md). |

## Decision record (use an existing spec, ADR or Work Packet)

- **Accepted**: source path/decision ID and intent; no invented authorization.
- **Inferred**: assumption, why it is reasonable, and uncertainty.
- **Alternatives**: viable choices; cost, blast radius, operational complexity.
- **Recommendation**: concrete choice with reason; non-goals and protected invariants.
- **Evidence and stop rule**: test that could disprove the choice, applicable gates, and when to stop or escalate.

Use these five bullets only if useful. Do not create a new permanent decision file for each task or duplicate authoritative product requirements. When a root-cause or factual assumption is disproved, update the relevant accepted decision before continuing. If a fix affects a previously accepted requirement, obtain the required scope decision rather than silently redefining success.

## Common traps and countermeasures

- A green CI badge is not proof of an actual customer journey: execute the real public surface and verify the system effect.
- An attractive demo is not a production architecture: validate installation, authorization, failure/recovery, and supported environments.
- Repeated audits discover open-ended improvements: define risk surface and stop condition; retain material confirmed defects, but do not endlessly expand scope.
- Optimizing average speed can hide tail regression and cross-user harm: measure p95/p99, success and fairness in relevant workloads.
- More agents or longer prompts can increase rework: only parallelize separable work and use independent review where it changes evidence quality. Do not assume an agent is independent merely because it has a different name.
- Old chat statements can conflict with the current product: verify current canonical requirements and accepted decisions first.

These are generic engineering failure modes, not inferred personality judgments. Private conversations, credentials, customer data or internal host details must not be placed in public engineering artifacts.
