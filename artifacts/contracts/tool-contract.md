# Tool contract

**Summary** — `<tool/adapter>` performs `<operation>` for `<caller>`. Its verified capability is `<behavior and evidence>`. Main checks requested operations against this record before admitting work. [Crew design](../../docs/executor_crews.md) · [Session paths](../../docs/auto_search_design.md#detailed-paths)

Complete one entry for each tool used by the crew, in its README or an existing tool inventory. Reuse verified tools. State any missing capability and the action it blocks.

| Contract | Fill in |
| --- | --- |
| Invocation | Existing tool or session adapter, exact command from the workspace root, runtime/dependencies, owner and permitted callers. |
| Inputs and boundaries | Session/plan/stage/attempt identity, accepted inputs and evidence view, read/write roots, protected inputs, isolated mutable state and cache settings if used. |
| Result | Stable output or artifact refs, meaning of exit/status, coverage and usage units, failure/retry semantics, how to detect an earlier completed or active invocation. |
| Verification | Offline command/fixture and expected result, last verified source and evidence. Give a budgeted live smoke separately if required, with cost ceiling and pass criterion. |

### Checks for the compiled runner

| Operation | Observable acceptance check |
| --- | --- |
| Preflight and routing | Verify the approved inputs, immutable scorer and source/settings snapshots. Trace the runner's outputs, temporary files, any databases or caches, and reports to permitted destinations. Check independent evaluations have isolated writable state. Verify any required checkpoint recovery or prefix continuation against the actual runner. |
| Admission and dispatch | Two competing launch requests cannot consume the same remaining slot or spend the protected confirmation/report allowance. Reserve a durable assignment/run ID before dispatch. Account for charged work, outstanding commitments, worker slots, applicable provider limits and deadline. |
| Provider and cost accounting | Exercise the services the campaign uses, including cache hits and retries where applicable. Count physical provider calls from nested workers against the shared limit. Separate new spending, replay and full candidate operating cost. Mark missing usage or pricing unknown and apply the plan's reservation rule until reconciled. |
| Recovery and evidence | Reconcile an ambiguous launch by durable ID. Give one layer responsibility for physical retries within the deadline and honor applicable provider delays. Keep a conservative reservation while usage is unknown. Retain linked attempts and return coverage and official evidence. When resuming, verify the checkpoint restores progress and all state needed to continue. |
| Access and reporting | Check that development workers cannot inspect protected confirmation material, including through shared summaries or indexes. Verify that the Scheduler's separate closeout view contains only results released for reporting, candidate inputs match the feedback protocol, and dashboard measurements trace to run artifacts. |

Record the result of each applicable check as `<capability, test, observed result/evidence, remaining limit>`. If the provider layer cannot enforce a required cap or the runner cannot prove routing, mark that launch blocked. [Search state](search-state.md) · [Build and run handoffs](build-run-handoffs.md)
