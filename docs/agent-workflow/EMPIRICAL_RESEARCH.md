# Empirical Research — make decisions falsifiable

This is a reusable on-demand method, not an additional universal review loop. It complements [DESIGN](../../standards/DESIGN.md), [QUALITY](../../standards/QUALITY.md), [TESTING](../../standards/TESTING.md), [AI_QA](../../standards/AI_QA.md) and [KNOWLEDGE](../../standards/KNOWLEDGE.md). Existing risk-based verification and mandatory gates remain authoritative.

## Bounded method

1. **State the hypothesis and opposite explanation.** What observable user/system problem is being solved? What evidence would show the proposal is unnecessary, incorrect, or harmful?
2. **Inspect primary evidence first.** Current code/spec, exact release or dependency contract, raw observations, official upstream docs and actual reproduction. Marketing claims and AI summaries are leads, not proofs. Compare against a clean control and check licensing before reuse.
3. **Define the comparison before measurement.** Freeze candidate/control revision, artifact, workload, permitted data, hardware/environment, time window, sample selection, metrics, acceptance and failure criteria. Distinguish measurement from a calculation or projection.
4. **Run the minimum decisive authorized test.** Native first, existing harness preferred. Include positive and negative controls, observable backend/network effects and applicable fault/recovery cases. Stop if production, credential or destructive authority is missing; do not make a substitute pass.
5. **Check competing explanations.** Verify data completeness, units, time windows, filters and source identity; separate measurement/tool errors from product errors. Re-run a focused test only when it distinguishes a plausible cause. Show failures, missing records, and limitations.
6. **Judge against the predeclared oracle.** Report passing, failing, partial or blocked evidence. Do not tune criteria after seeing results or claim statistical confidence without sample size and method. Changes informed by observed samples make those samples development/qualification, not holdout.
7. **Act and preserve learning.** Keep the existing accepted spec/ADR or Work Packet current; record verified findings, rejected alternatives, reproducible minimal test and exact-head evidence. If results contradict the idea, revise or reject it rather than defending sunk cost. Continue independent authorized work during blocked waits.

## Representative checks

- Performance: compare identical task and correctness, actual E2E elapsed time vs component and model time, p50/p95/p99, success/failure, work units, bandwidth/CPU/RSS and concurrent-user fairness. Report n and hardware; do not generalize a fixture to production.
- Detection or incident reporting: preserve source/alert/tenant/time identity; compare original fields; distinguish signal, attempted behavior, successful outcome and unknown. Use group-separated held-out data and analyst gold separate from worker inputs. Count abstentions and missed evidence, not only matched records.
- UX: use actual rendered implementation at relevant widths/states, full keyboard/click flow, expected effect, recovery and owner review. Mockups and fixture tests are supporting evidence only.
- Installation/recovery: real supported machine/environment and install artifact where required; verify resulting service, permissions, state, network effects, rollback/recovery and cleanup. A same-machine fixture is not proof of new-machine disaster recovery.

## Independent comparison, only when warranted

When the decision needs it, freeze identical authorized inputs and task, select meaningful control arms, use independently started contexts and the same model/settings where comparison requires them. Keep gold and other arms' outputs hidden from workers. Score via predeclared observable facts, separate adjudication, costs and missing outputs. A blind model comparison is advisory unless the applicable gate explicitly qualifies it; a model agreeing with another is not independent human ground truth. Do not run extra agents by default or multiply expensive regression merely to claim independence.

## Compact result record

```text
Claim / alternative:
Canonical requirement / authority:
Control and candidate exact refs:
Environment, observation window, workload, n:
Predeclared acceptance + falsifier:
Actual results (including negatives, unknowns, failures):
Evidence references (safe and access-controlled):
Verdict + decision:
Next action / stop condition:
```

Use the existing test receipt, spec, PR or Work Packet; no additional mandatory ledger. Reconcile changed accepted decisions and relevant new evidence at the end of a batch or an already planned periodic review. Do not repeatedly reread unchanged repositories, add an always-on scanner, or store raw private conversations or sensitive operational evidence in public Git. Escalate only when concrete unresolved risk, changed evidence or required gates justify widening.
