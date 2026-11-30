# Search Loop

Search Loop helps a human and an AI crew search for better solutions under a limited budget. A human chooses the objective and approves how success is measured. The crew proposes, builds, and evaluates candidates, keeping the evidence behind each decision.

## Quick start

Compilation uses Python 3.11 or later. Run commands from the workspace root. The examples below assume Search Loop is checked out there. For a nested checkout, prefix the generator and compiler paths with its directory.

1. **Generate a draft.** Skip this optional step if you already have a plan. Otherwise, give the generator your objective, benchmark protocol, constraints, and any proposed strategy or development evidence. It writes the draft to `campaigns/<session_id>/plan.md` by default. For a custom experiment root, use `output_path="<EXP_ROOT>/<session_id>/plan.md"` to draft directly in the intended session directory. [Plan generator guide](refs/plan_generators/README.md) · [Generator prompt](refs/plan_generators/generate_plan.md)

   ```text
   Follow refs/plan_generators/generate_plan.md with campaign_brief="<your campaign brief>".
   ```

2. **Review and approve the plan.** Check the benchmark protocol, verified metrics, selection rule, search scope and strategy, development and reserved confirmation evidence, resource limits, and stopping conditions. If you prescribe how search state is organized, the crew follows it. If you leave that open, the Scheduler can keep a ranked queue or use MCTS when the tree helps it make a search decision. Record your approval of the revision. [Search planning](docs/auto_search_design.md#search-planning)
3. **Compile from the approved plan path.** Copy [settings.example.toml](settings.example.toml) to `settings.toml` and configure the workspace roots, models, framework and benchmark bindings for your plan. Pass both paths to the setup session. Relative paths resolve from the workspace root. [Compilation entry point](artifacts/compile/compile_plan.md)

   ```text
   Follow artifacts/compile/compile_plan.md with search_plan_path="<path to the approved search plan>" and settings_path="settings.toml".
   ```

   Setup pins the plan and its session runner under `<EXP_ROOT>/<session_id>/`, even when the source plan is elsewhere. It pins the selected settings in the crew’s `bindings/settings.toml`, records their SHA-256, and returns the crew version, readiness, README, and exact Python start and resume commands.

4. **Start Main.** Once the crew is ready, run its generated start command in an interactive terminal at the workspace root. Copy the exact command from the crew README. It has this form:

   ```bash
   python3 -B <EXP_ROOT>/<session_id>/agents/<crew_version>/host/launch.py start
   ```

   The launcher opens the registered primary and submits the crew’s bound goal automatically. Use the same command with `resume` to reconnect or `check` to verify the binding. The primary session launches `Main`, owns the goal and relays human steering. Search-Scheduler makes research decisions and interprets released results at closeout. Main checks limits, dispatches work and publishes the Scheduler's conclusions with costs and status. Follow progress in `dash.md` and read the results in `summary.md`. [Goal prompt](artifacts/prompts/main-start.md) · [Main agent](artifacts/agents/Main.toml)

Inspect costs for each compilation and search phase, timing, queue history and concurrent operations with the [profile viewer](profiling/README.md).

## Repository structure

- [docs/](docs/) contains the search blueprint, crew responsibilities, and future work.
- [refs/](refs/) contains optional idea and plan generators. You can also supply your own approved plan.
- [artifacts/](artifacts/) contains the compile prompt and compiler roles, runtime agent definitions, startup prompt, handoff contracts, launcher, and recorder.
- [tests/](tests/) exercises role binding, launch behavior, and the profiling format with offline fixtures.
- [tutorial/](tutorial/) walks through a 15-minute weighted Max-Cut search, from the greedy baseline through a frozen comparison.

## License

Copyright 2026 Yaochen Hu.

The contents of this repository are licensed under the [Apache License, Version 2.0](LICENSE).
