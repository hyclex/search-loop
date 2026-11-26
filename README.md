# Auto search quick start

Generate a search plan from a campaign brief, review and approve it, then compile it and launch the campaign. If you already have an approved plan, start at step 3. All paths and runner commands below start at the workspace root. [Search blueprint](auto_search_design.md) · [Crew roles and pipeline](executor_crews.md)

## Plan, compile and launch a campaign

1. **Generate a draft.** Give the plan generator your objective, constraints, and any proposed strategy or development evidence. It writes a draft to `auto_explore/<session_id>/plan.md` by default. [Plan generator guide](plan_generators/README.md) · [Generator prompt](plan_generators/generate_plan.md)

   ```text
   Follow docs/auto_search_designs/plan_generators/generate_plan.md with campaign_brief="<your campaign brief>".
   ```

2. **Review and approve the plan.** Check the benchmark protocol, verified metrics, selection rule, search scope and strategy, development and reserved confirmation evidence, resource limits, and stopping conditions. If you prescribe how search state is organized, the crew follows it. If you leave that open, the Scheduler can keep a ranked queue or use MCTS when the tree helps it make a search decision. Record your approval of the revision. [Search planning](auto_search_design.md#search-planning)
3. **Compile from the approved plan path.** Use this request in a setup session. It invokes both compilers and returns the crew version, readiness, README, and exact Python start and resume commands. [Compilation entry point](compile_plan.md)

   ```text
   Follow docs/auto_search_designs/compile_plan.md with search_plan_path="<path to the approved search plan>".
   ```

4. **Start Main.** Once the crew is ready, run its generated start command in an interactive terminal at the workspace root. Copy the exact command from the crew README. It has this form:

   ```bash
   python3 -B auto_explore/<session_id>/agents/<crew_version>/host/launch.py start
   ```

   The launcher opens the registered primary and submits the crew’s bound goal automatically. Use the same command with `resume` to reconnect or `check` to verify the binding. The primary session launches `Main`, owns the goal and relays human steering. Search-Scheduler makes research decisions and interprets released results at closeout. Main checks limits, dispatches work and publishes the Scheduler's conclusions with costs and status. Follow progress in `dash.md` and read the results in `summary.md`. [Goal prompt](templates/main-start.md) · [Main agent](templates/Main.toml)

## Template index

| Task | Template and consumer |
| --- | --- |
| Compile the crew | [Compilation handoff](templates/compile-handoff.md) for both compilers, [tool contract](templates/tool-contract.md) for the Implementer and runner |
| Launch and coordinate the campaign | [Python launcher](templates/launch.py) and its [bound goal](templates/main-start.md) and [Main agent](templates/Main.toml) for orchestration |
| Decide and record the next experiment | [Search-Scheduler](templates/search-scheduler.toml) decides and Main commits the [search state](templates/search-state.md) |
| Plan and implement one variant | [Solution-Planner](templates/solution-planner.toml), [Solution-Implementer](templates/solution-implementer.toml), and [build and run handoffs](templates/build-run-handoffs.md) |
| Evaluate, recover, and confirm | [Solution-Executor](templates/solution-executor.toml) and [finalist freeze](templates/finalist-freeze.md) for Main to record the Scheduler's selection and dispatch the runner |
| Ask for steering or close a session | [Human report](templates/human-report.md) with the Scheduler's research judgment and Main's operational status |

## License

Copyright 2026 Yaochen Hu.

The contents of this repository are licensed under the [Apache License, Version 2.0](LICENSE).
