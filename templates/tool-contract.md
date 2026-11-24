# Tool contract

**Summary** — `<tool/adapter>` performs `<operation>` for `<caller>`. Its verified capability is `<behavior and evidence>`. Main uses this record to decide which stages the crew may run. [Crew design](../executor_crews.md) · [Session paths](../auto_search_design.md#detailed-paths)

Complete one entry for each tool used by the crew, in its README or an existing tool inventory. Reuse verified tools. State any missing capability and the action it blocks.

| Contract | Fill in |
| --- | --- |
| Invocation | Existing tool or session adapter, exact command from the workspace root, runtime/dependencies, owner and permitted callers. |
| Inputs and boundaries | Session/plan/stage/attempt identity, accepted inputs and evidence view, read/write roots, protected inputs, cache mode/path and isolated mutable state. |
| Result | Stable output or artifact refs, meaning of exit/status, coverage and usage units, failure/retry semantics, how to detect an earlier completed or active invocation. |
| Verification | Offline command/fixture and expected result, last verified source and evidence. Give a budgeted live smoke separately if required, with cost ceiling and pass criterion. |

### Checks for the compiled runner

| Operation | Observable acceptance check |
| --- | --- |
| Preflight and routing | Show approved task selection, immutable scorer and source/settings snapshots, native outputs, temp files, databases, response cache and reports resolved to permitted destinations. Check two independent streams have isolated writable state. Record which development selections, recovery and prefix continuation the runner actually supports. |
| Admission and dispatch | Two competing launch requests cannot consume the same remaining slot or spend the protected confirmation/report allowance. Reserve a durable assignment/run ID before dispatch. Account for charged work, outstanding commitments, worker slots, physical provider limits and deadline. |
| Provider and cost accounting | Exercise chat, embedding, cache hit and retry paths where applicable. Count physical calls from nested workers against the shared limit. Separate new spending, replay and full candidate operating cost. Mark missing usage or pricing unknown and apply the plan's reservation rule until reconciled. |
| Recovery and evidence | Reconcile an ambiguous launch by durable ID. One layer owns physical retries, backs off on transient failures within the deadline, and honors provider retry delays. Keep a conservative reservation while usage is unknown. Retain linked attempts, test recovery of a committed boundary and both memories when required, and return coverage and official-evidence refs. |
| Access and reporting | Check worker inputs exclude protected confirmation material, solver views exclude evaluator details, and the dashboard reads permitted derived measurements from preserved run artifacts. |

Record the result of each applicable check as `<capability, test, observed result/evidence, remaining limit>`. If the provider layer cannot enforce a required cap or the runner cannot prove routing, mark that launch blocked. [Search state](search-state.md) · [Build and run handoffs](build-run-handoffs.md)
