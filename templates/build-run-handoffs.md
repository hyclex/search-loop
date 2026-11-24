# Build and run handoffs

**Summary** — Use one planning/implementation lane per session. Main dispatches each assignment and records its result. Independent evaluations can overlap within the approved limits. Fill the relevant sections in the dispatch or return message and link existing artifacts. [Crew design](../executor_crews.md) · [Search state](search-state.md)

Every dispatch includes `<session ID, approved plan revision, crew version, assignment ID, stage, input IDs and permitted evidence refs, allowed writes, expected return>`. The task-solving agent receives only its declared task/environment observations and allowed feedback.

| Handoff through Main | Fill in |
| --- | --- |
| Search-Scheduler → Main | `<ranked idea IDs or next-stage recommendations, parent IDs, hypothesis, evidence, intended change, expected cost or information gained, promotion/pruning justification>`. |
| Main → Solution-Planner | `<selected idea, parent snapshots, comparison, scope, verification target>`. Return `<implementation plan, code/dependencies to reuse, files to change, checks and launch contract>`. |
| Main → Solution-Implementer | `<accepted implementation plan and assigned variant directory>`. Return `<variant ID, entrypoint and adjacent descriptor, recoverable source including local changes, offline check results, obstacles>`. |
| Main → Solution-Executor | `<verified variant/run ID, reservation, stage and repetition, approved root-launched command, settings, isolation and cache routing, expected completion evidence, retry/recovery limits>`. |
| Solution-Executor → Main at dispatch | `<durable run ID, reservation, runner receipt or unknown launch outcome, where Main can collect status>`. The worker can return while the job runs. |
| Runner → Main at completion, or Executor → Main on reconciliation | `<run and linked attempt IDs, native status, reason, actual coverage, permitted evidence refs, usage/cost coverage, released or unresolved commitment, proposed next action>`. |

### Build and run checks

- Record separate task/adaptation memories and their preparation and update pipelines, feedback access, lifetime and reset in the variant descriptor. Identify controls and any disabled components. [Variant and run records](../../Research_Workflow.md#variant-and-run-records)
- Bind an admitted run to recoverable code, actual settings, stage-specific ordered task selection, starting memories and the protected scorer. For fresh matched repetitions select `no_cache` and isolate memory, benchmark state and outputs. Complete both updates before advancing within a stream.
- Preserve the evidence from a failed build or launch before repair. An implementation defect returns to the build lane. A completed poor result returns to Search-Scheduler as scientific evidence. Record a deliberate prune with its actual coverage and decision basis.
- After interruption, reconcile the launch ID and inspect the runner's saved lineage. For a validated recovery, capture the new attempt's ID, parent, original source/settings, committed task boundary and both restored memories. A promotion from a completed short run starts from the declared initial state unless continuation was separately verified. [Recovery contract](../../../MetaWeft/experiment/appworld/README.md#recovery)

Place variant code under `auto_explore/<session_id>/variants/<variant_id>/` and raw run artifacts under `raw_logs/auto_explore/<session_id>/runs/<run_id>/`. Return permitted evidence pointers. Main owns shared state, dashboard and decisions. [Admission and tool checks](tool-contract.md) · [Confirmation handoff](finalist-freeze.md)
