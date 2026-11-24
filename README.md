# Auto search quick start

Generate a search plan from a campaign brief, review and approve it, then compile it and launch the campaign. If you already have an approved plan, start at step 3. All paths and runner commands below start at the workspace root. [Search blueprint](auto_search_design.md) · [Crew roles and pipeline](executor_crews.md)

## Plan, compile and launch a campaign

1. **Generate a draft.** Give the plan generator your objective, constraints, and any proposed strategy or development evidence. It writes a draft to `auto_explore/<session_id>/plan.md` by default. [Plan generator guide](plan_generators/README.md) · [Generator prompt](plan_generators/generate_plan.md)

   ```text
   Follow docs/auto_search_designs/plan_generators/generate_plan.md with campaign_brief="<your campaign brief>".
   ```

2. **Review and approve the plan.** Check the metric implementation and its verification result, the selection rule, search scope and strategy, development and reserved confirmation evidence, resource limits, and stopping conditions. Resolve open decisions and record your approval of the revision. [Search planning](auto_search_design.md#search-planning)
3. **Compile from the approved plan path.** Use this request in a setup session. It invokes both compilers and returns the crew version, readiness, README, and startup prompt. [Compilation entry point](compile_plan.md)

   ```text
   Follow docs/auto_search_designs/compile_plan.md with search_plan_path="<path to the approved search plan>".
   ```

4. **Start Main.** From the workspace root, submit the versioned `main-start.md` as written in the primary Codex session. It launches the named `Main` agent with the campaign inputs filled in. The primary session owns the goal and relays human decisions. Main coordinates the workers and returns the closing report. Follow progress in `dash.md` and read the results in `summary.md`. [Goal prompt](templates/main-start.md) · [Main agent](templates/Main.toml)

## Template index

| Task | Template and consumer |
| --- | --- |
| Compile the crew | [Compilation handoff](templates/compile-handoff.md) for both compilers, [tool contract](templates/tool-contract.md) for the Implementer and runner |
| Launch and coordinate the campaign | [Goal prompt](templates/main-start.md) for the primary session and [Main agent](templates/Main.toml) for orchestration |
| Rank ideas and commit the queue | [Search-Scheduler](templates/search-scheduler.toml) and [search state](templates/search-state.md) for the Scheduler and Main |
| Plan and implement one variant | [Solution-Planner](templates/solution-planner.toml), [Solution-Implementer](templates/solution-implementer.toml), and [build and run handoffs](templates/build-run-handoffs.md) |
| Evaluate, recover, and confirm | [Solution-Executor](templates/solution-executor.toml) and [finalist freeze](templates/finalist-freeze.md) for Main and the trusted runner |
| Ask for steering or close a session | [Decision and closing report](templates/human-report.md) for Main |

## License

Copyright 2026 Yaochen Hu.

The contents of this repository are licensed under the [Apache License, Version 2.0](LICENSE).
