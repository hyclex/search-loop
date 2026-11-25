# Finalist freeze

**Summary** — Search-Scheduler selected `<finalist and comparator IDs>` in `<development decision ref>`. At `<time>`, Main records that selection and freezes the inputs for `<approved confirmation protocol/revision>`. The reserved allowance is `<cost/time>`. Record the freeze before the first confirmation observation. [Evaluation and confirmation](../auto_search_design.md#evaluation-and-confirmation)

| Freeze field | Fill before launch |
| --- | --- |
| Selection | Shortlist, plan's selection rule, supporting development evidence, uncertainty and reason for each finalist. |
| Frozen artifacts | Finalists and matched references, descriptor, immutable source and settings, scorer version. Include prompts, solver model and effort for candidates that use them. |
| Protected selection | Opaque reference to the unseen evaluation units set aside before search, partition custodian or access-controlled runner, check of disjointness from inspected development evidence. |
| Matched protocol | Evaluation units, repetitions, budgets, feedback, comparison and uncertainty reporting. Pin order, initialization, reset boundaries and fresh-call settings where applicable. |
| Admission | Freeze ID/time and plan revision, authorized run IDs or allocation, allowance, deadline, retry/recovery policy and rule for incomplete evidence. |

Main dispatches the frozen setup to Solution-Executor. Resolve the protected selection inside the authorized runner. Keep held-out content and outcomes out of proposal and build contexts. The candidate receives only the observations and feedback permitted by the frozen protocol. For a MetaWeft campaign, bind both initial memories and their permitted within-stream updates. [Run handoff](build-run-handoffs.md)

If the comparison uses inspected tasks, label it **exposed replication**, including when the source, settings and analysis were frozen before fresh runs. If no eligible finalist or confirmation budget remains, record the reason and evidence gap in the closing report.

**Closeout** — `<freeze ID, run/attempt evidence refs, actual coverage, protocol deviations, matched outcomes and uncertainty, cost coverage, status of the claim>`. Release only the results authorized for the Scheduler's separate closeout assignment. If confirmation evidence informs a further change, record its new development status and require a fresh unseen partition for a later confirmation claim. Link the closeout from the [human report](human-report.md).
