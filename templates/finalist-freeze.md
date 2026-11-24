# Finalist freeze

**Summary** — At `<time>`, Main freezes `<finalist and comparator IDs>` for `<approved confirmation protocol/revision>` on the strength of `<development decision ref>`. The reserved allowance is `<cost/time>`. Record this in the session decision history before the first confirmation observation. [Evaluation and confirmation](../auto_search_design.md#evaluation-and-confirmation)

| Freeze field | Fill before launch |
| --- | --- |
| Selection | Shortlist, plan's selection rule, supporting development evidence, uncertainty and reason for each finalist. |
| Frozen artifacts | Finalists and matched references, descriptor, immutable source/settings/prompt snapshots, solver model and effort, scorer version. |
| Protected selection | Opaque reference to the unseen streams set aside before search, partition custodian or access-controlled runner, check of disjointness from inspected development evidence. |
| Matched protocol | Reference to fixed task order and stream boundaries, independent repetitions, initial task/adaptation memories, reset and feedback rules, fresh-call mode, budgets, comparison and uncertainty reporting. |
| Admission | Freeze ID/time and plan revision, authorized run IDs or allocation, allowance, deadline, retry/recovery policy and rule for incomplete evidence. |

Main dispatches the frozen setup to Solution-Executor. Resolve the protected task selection inside the authorized runner. Keep held-out content and outcomes out of proposal and build contexts, and evaluator details out of the solver's prompts and both memories. The task solver may update both memories during a stream under the frozen protocol. [Run handoff](build-run-handoffs.md)

If the comparison uses inspected tasks, label it **exposed replication**, including when the source, settings and analysis were frozen before fresh runs. If no eligible finalist or confirmation budget remains, record the reason and evidence gap in the closing report.

**Closeout** — `<freeze ID, run/attempt evidence refs, actual coverage, protocol deviations, matched outcomes and uncertainty, cost coverage, status of the claim>`. If confirmation evidence informs a further change, record its new development status and require a fresh unseen partition for a later confirmation claim. Link the closeout from the [human report](human-report.md).
