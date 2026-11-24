# Human report

**Summary** — `<session / plan revision / as of>`. **Finding** — `<one evidence-backed sentence with its evaluation stage>`. **Decision** — `<one decision needed, or none>`. **Next** — `<authorized action or stopping reason, remaining budget/deadline>`.

Main uses the short form for updates and steering. Add the evidence table for a checkpoint or final report. Keep `auto_explore/<session_id>/dash.md` current, record decisions in `decisions.md` and publish the closeout in `summary.md`. Preserve prior report versions under the session's raw search records. [Reporting and paths](../auto_search_design.md#logs)

### Steering

| Prompt | Fill when a human decision is needed |
| --- | --- |
| Decision and reason | `<what exceeds the approved objective, scope, evidence protocol or resources, with supporting link>` |
| Options | `<recommended choice, credible alternative, and effect of each on scope, evidence, time or cost>` |
| While pending | `<affected action held, independent approved work that can proceed, latest useful decision time if relevant>` |
| Resolution | `<choice, time, decision link, applicable plan revision and first affected assignments>` |

### Evidence and closeout

| Variant and matched comparator | Stage / protocol / run refs | Actual stream coverage and repetitions | Performance, uncertainty and operating cost |
| --- | --- | --- | --- |
| `<IDs, frozen version when applicable>` | `<development, exposed replication or unseen confirmation, plus full/prefix/proxy>` | `<completed/planned, failures or degradation>` | `<matched measures, units, cost coverage>` |

- **Observed** — `<candidate counts proposed/evaluated, provisional performance–cost shortlist, discovery maxima, frozen confirmation outcomes, negative results or incomplete work>`. Link the runs and [freeze record](finalist-freeze.md).
- **Interpretation and limits** — `<what comparison supports the claim, what remains uncertain, how a proxy or partial run influenced decisions>`.
- **Resources and next decision** — `<search spending including build and repair, currency or credits by unit, cache reuse and unknowns, candidate operating costs, remaining commitments and reserve, why continue or stop>`. [Search state](search-state.md)
