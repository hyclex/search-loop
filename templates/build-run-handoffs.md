# Build and run handoffs

**Summary** — Search-Scheduler chooses the idea or evaluation stage. Main checks admission, dispatches each assignment and records its result. Use one planning/implementation lane per session. Independent evaluations can overlap within the approved limits. [Crew design](../executor_crews.md) · [Search state](search-state.md)

Every dispatch includes `<session ID, approved plan revision, crew version, assignment ID, stage, input IDs and permitted evidence refs, allowed writes, expected return>`. The candidate receives only the inputs and feedback permitted for its stage.

| Handoff through Main | Fill in |
| --- | --- |
| Search-Scheduler → Main | `<input state revision, decision and ranked idea IDs or chosen next stage, parent IDs, hypothesis, evidence, intended change, expected cost or information gained, rationale, strategy state changes if used>`. |
| Main → Solution-Planner | `<selected idea, parent snapshots, comparison, scope, verification target>`. Return `<implementation plan, code/dependencies to reuse, files to change, checks and launch contract>`. |
| Main → Solution-Implementer | `<Solution-Planner's implementation plan and assigned variant directory>`. Return `<variant ID, entrypoint and adjacent descriptor, recoverable source including local changes, offline check results, obstacles>`. |
| Main → Solution-Executor | `<verified variant/run ID, reservation, stage and repetition, approved root-launched command, settings, input/output routing and isolation, cache settings if used, expected completion evidence, retry/recovery limits>`. |
| Solution-Executor → Main at dispatch | `<durable run ID, reservation, runner receipt or unknown launch outcome, where Main can collect status>`. The worker can return while the job runs. |
| Runner → Main at completion, or Executor → Main on reconciliation | `<run and linked attempt IDs, native status, reason, actual coverage, permitted evidence refs, usage/cost coverage, released or unresolved commitment, recovery options if needed>`. |

### Build and run checks

- Record the parent, intended changes, dependencies, feedback access and campaign-specific design fields in the variant descriptor. Identify controls and any disabled components. For stateful candidates, describe what persists, when it changes and how it resets. [Variant and run records](../../Research_Workflow.md#variant-and-run-records)
- Bind an admitted run to recoverable code, actual settings, stage-specific evaluation inputs and the protected scorer. Isolate writable state and outputs between independent evaluations. For a stateful stream, preserve its order and initial state and complete the required updates before advancing. Fresh stochastic repetitions require independent samples.
- Preserve the evidence from a failed build or launch before repair. An implementation defect returns to the build lane. A completed poor result returns to Search-Scheduler as scientific evidence. Record a deliberate prune with its actual coverage and decision basis.
- After interruption, reconcile the launch ID and inspect the runner's saved lineage. If the runner supports verified recovery, record the new attempt's ID, parent, original source/settings, checkpoint and state required to resume. A promotion from a completed prefix starts from the declared initial conditions unless continuation was separately verified and planned.

Place variant code under `auto_explore/<session_id>/variants/<variant_id>/` and raw run artifacts under `raw_logs/auto_explore/<session_id>/runs/<run_id>/`. Return permitted evidence pointers. Main commits the shared state and dashboard and records each research decision with Search-Scheduler's rationale. [Admission and tool checks](tool-contract.md) · [Confirmation handoff](finalist-freeze.md)
