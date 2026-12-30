# Project Goals — define the result before acting

This guide turns existing accepted requirements into an outcome contract. It does not introduce a new mandatory file, product roadmap, release gate or KPI. The target repository's current canonical specification, roadmap, release contract and the owner's explicit decisions control. See [DESIGN](../../standards/DESIGN.md), [CORE](../../standards/CORE.md), [USER_ACCEPTANCE](../../standards/USER_ACCEPTANCE.md) and [RELEASE](../../standards/RELEASE.md).

## Minimal outcome contract

Record the following in an existing roadmap item, specification or Work Packet when material; skip fields already explicit there.

| Field | What to capture |
|---|---|
| User mission | Who uses which public surface to achieve what outcome? |
| Scope / non-goals | Accepted release/milestone, supported environments and excluded behaviors; link authoritative source and revision. |
| Invariants | Security, data integrity, isolation, usability, installation and recovery properties relevant to the outcome. |
| Acceptance | Observable mission, input, expected backend or network effect, negative and recovery checks. Define applicable measurable values or point to the existing contract. |
| Evidence | Test/scenario ID, exact SHA/artifact, environment and results; identify fixture vs actual system and actual user. |
| Stop / escalation | Done when required gates and risk-specific findings converge; stop/escalate when a real prerequisite or owner decision blocks work; track optional ideas separately. |

**Do not set an arbitrary numeric target to make a plan look measurable.** Use accepted thresholds, or propose a target with a representative measurement and explicitly label it as a proposal. Distinguish implemented, locally verified, CI-qualified, actual user verified and release approved.

## Portfolio examples (non-normative routing, not status or new commitments)

The product repositories own their product truth. These public outcome examples illustrate what to verify; follow their current, versioned contracts rather than treating this table as a specification.

| Product and public starting point | Outcome | Evidence of success |
|---|---|---|
| [Link](https://github.com/datarelay-labs/datarelay-link) | Required authorized connections to isolated systems, without connecting entire networks; operators can follow the supported setup and management flow. | Current public CLI/user scenarios, real supported Server/Agent installation, authorized and denied access, expected destination effect, user/host isolation, service continuity/recovery and exact candidate required gates. UI/team management only where the applicable approved version includes it. |
| [Reach](https://github.com/datarelay-labs/datarelay-reach) | An authorized person and AI can use supported applications, including Browser/RDP and Native API where applicable, coherently and safely. | Real public user journey, verified login/session/control boundaries, correct observed application results, cross-user isolation, file/evidence integrity and applicable actual target tests; matched workload latency and bytes with correctness preserved. |
| [Control](https://github.com/datarelay-labs/datarelay-control) | Collect, transform, protect and deliver one stream through approved routes to destinations with observable governance. | Source-to-destination trace, route policy correctness (including denied/quarantined cases), delivery/replay and failure/recovery, operator UI and applicable release gates. Do not assume data delivery from a dashboard counter alone. |
| [Grant](https://github.com/datarelay-labs/datarelay-grant) | Explicit, authorized human decision gates automated execution. | Actual approved/pending/denied request transitions, identity and authorization, effect occurs only with valid approval, rejection/revocation/replay and recovery outcomes under supported interfaces. |
| [AI-SOC Analyst Report](https://github.com/isoc-labs/ai-soc-analyst) | Repeatable, decision-ready, evidence-based investigations and reports. | Current project plan and independent evaluation rubric: correct scope/alert accounting/field provenance and uncertainty, readable actionable reports, real investigation and independent human evaluation (project's initial 85/100 plus mandatory gates). No substitution of formatting/CI or model agreement for actual analysis quality. |

For each active workstream, bind the outcome to the actual approved local version and canonical requirement. Do not change an in-flight candidate, extend support scope, or restart testing merely to adopt this guide. No need for every project to maintain a second product goal table.

## Progress and completion

Report the actual remaining work, not a percentage derived from test or document counts. A milestone can be implementation-complete and qualification-incomplete. Use PASS / FAIL / BLOCKED / NOT_RUN / PARTIAL with evidence and cause as applicable; only the project gate defines terminal qualification. Do not merge, deploy, release or perform destructive work without the applicable authority. Once complete, preserve concise evidence, close durable coordination according to [SESSION_CONTINUITY](../../standards/SESSION_CONTINUITY.md), and stop the workstream.
