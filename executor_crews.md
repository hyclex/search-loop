# The Executor Crews

Given an agreed search plan, two compiler agents prepare the crew. I submit the generated goal prompt to launch `Main`. The Search-Scheduler decides which ideas to pursue and delivers the research findings. Main monitors the campaign, dispatches the agreed work, and relays those findings with the execution record. The plan binds the crew to the benchmark and its evaluation protocol. [Auto search design](auto_search_design.md) · [Quick start](README.md)

## A Few Principles

These are my thoughts on how to reduce the token cost and improve the overall reliability.

- **Informative Context Only**. When an LLM call takes inputs from other agents, we should include only the information relevant to its task. Give the worker the objective, permitted evidence, expected output, and a way to check it.
- **Suitable Model and Thinking Level**. New candidate proposals, planning, implementation, and monitoring need different levels of reasoning. I use the LLM tags below so we can change the model for a role in one place.
- **Proactive Context Management**. We should manage the context for each LLM call before it reaches the limit. Structure the contents hierarchically. Start with a short summary and point to the complete evidence when the current judgment needs it.
- **Memory and State Design Supporting Versatile Continual Exploration**. Store past results, decisions, and their supporting evidence so future runs can reuse what has been established. Keep this search history separate from any state that evolves within a candidate's run.
- **Maximize the Use of Code- and Script-Based Tools**. An AI agent can investigate a complex solution. For repeated experiments, use verified code for launching, monitoring, accounting, and reporting to reduce coding-agent credit consumption.

## Assumptions and conventions

All paths are relative to the workspace root. [Detailed paths](auto_search_design.md#detailed-paths)

- `EXP_ROOT` is `auto_explore/`. Under `<session_id>/`, keep the agreed plan, compiled crew, exploration code, state, and high-level reports. This directory should be lightweight enough to inspect the exploration.
- `RAW_ROOT` is `raw_logs/auto_explore/`. Under `<session_id>/`, keep the complete experiment trajectories, search-agent traces, and response cache when used.
- `TOOL_ROOT` is `tool/`. Develop shared tools here during setup. Tools used only by the current search session belong in `EXP_ROOT/<session_id>/runner/`. During bounded search, writes stay in the two approved search trees.

## Common Memory Designs

These are the critical data structures for the search process. At the compilation stage, we should settle their format with templates or existing tools so the agents can use them consistently. [Search state template](templates/search-state.md)

### States

**Solution Idea** — The specifications needed to drive a detailed implementation of a solution. Record its ID, parent ideas or variants, supporting observation, hypothesized mechanism, intended changes, and comparison. An implemented idea becomes a *variant*. Each evaluation attempt of a variant is a *run* with its own ID.

**Monte Carlo tree search (MCTS) states** — Honor any search strategy and state organization specified in the plan. When the plan leaves the representation open, the Search-Scheduler can use MCTS state if tracking branches would improve an actual choice within the approved strategy. For example, visits and outcomes can help allocate the next evaluation between a promising branch and a less explored one. Record why the tree helps, what a node and an expansion represent, and how permitted evaluation evidence updates the visits and value of the affected nodes. Link nodes to stable idea or artifact IDs and preserve complementary parent references. When the archive and queue suffice, use them directly. [Search state template](templates/search-state.md) · [AIRA-dojo](https://arxiv.org/abs/2507.02554) · [ADAS](https://arxiv.org/abs/2408.08435) · [GEPA](https://arxiv.org/abs/2507.19457)

**Queue of Solution Ideas** — An ordered list of idea IDs to work on next. The Search-Scheduler sets their priority and evaluation stage using permitted development evidence.

**Search State** — The queue, strategy-specific state when used, variant and run IDs, resource assignments and consumption, active jobs, goal status, and evidence links. The Search-Scheduler returns its research decision and any state changes against the revision it read. `Main` alone commits changes to `state.json`, records the author and basis of each decision, and serializes shared-index updates across sessions.

### Storage

Keep raw experiment trajectories and run snapshots in `RAW_ROOT/<session_id>/runs/<run_id>/`, search-agent traces and accounting in `search/` under the same session, and any response store in `cache/`. Record timing and applicable resource usage for each operation. For model calls include settings, token usage, and coding-agent credits or provider costs as available. Report search spending separately from the candidate's operating cost, identify any cache reuse, and mark missing measurements as unknown.

Keep the compiled crews under `EXP_ROOT/<session_id>/agents/<crew_version>/` and snapshot the active instructions under `prompts/` in the session. I use `dash.md` to follow progress, `decisions.md` to see why a choice was made, and `summary.md` to review the result and the next decision. Each summary links back to the original evidence. [Human report template](templates/human-report.md)

## The Agents, Roles, Configurations, Typical I/Os and Typical Tricks

---

Here is the typical template for the agents.

```text
Name: The meaningful ID that other parts of the system can refer to.
Responsibility: The functionality and scope.
LLM spec: The model and reasoning level.
Suggested Inputs: Useful inputs, including where to find further detail.
Outputs: What the next agent or the human receives.
Core concern: The design issue the agent should pay particular attention to.
Remarks: My notes.
```

---

Mapping for LLM specs

Since LLMs are constantly evolving, I use a few tags for their capabilities. The agents below use these tags. Resolve the actual model and reasoning level once per crew version and record any campaign override. If the candidate uses a model, record it separately in the variant's evaluation settings.

- Arch-Analyzer — GPT-6.2 Astra Ultra
- Analyzer — GPT-6.2 Astra Max
- Power-Implementer — GPT-6.2 Astra High
- Implementer — GPT-6.2 Sol High
- Monitor — GPT-6.2 Sol Medium

---

Typical Inputs

- **Search plan** — The agreed `plan.md`. It defines the objective, search scope, starting variants, candidate generation strategy, selection rule, evaluation protocol, and resource limits. Each agent gets the view of the approved revision that its role may access. [Search Planning](auto_search_design.md#search-planning)

### System Level Optimization Crews

```text
Name: Compile-Planner
Responsibility: Combine the general auto search design and executor crews with the
  specific search plan. Plan the actual crew and supporting tools for this session.
LLM spec: Arch-Analyzer
Suggested Inputs: auto_search_design.md, executor_crews.md, agreed search plan, and, when useful, previous
  crew versions and profiling information.
Outputs: A versioned compile-plan.md tied to the approved plan revision. Give the
  files to produce, who uses them, and how to check their handoffs.
Core concern: Generate reusable scripts/codes/tools wherever possible for every agent. Identify capabilities the
  runner or host still needs before the crew can rely on them.
Remarks: Run during setup. Use a fresh crew version for a subsequent compilation.
```

[Compile-Planner](Compile-Planner.toml) · [Compilation handoff](templates/compile-handoff.md)

```text
Name: Compile-Implementer
Responsibility: Follow the implementation plan from Compile-Planner.
LLM spec: Power-Implementer
Suggested Inputs: The versioned compilation plan and its pinned search plan.
Outputs: Main.toml, the four worker TOMLs, the bound main-start.md goal prompt,
  the session tools, and a crew README with launch instructions and check results.
Core concern: Verify that the primary session can launch Main and that Main can
  dispatch each named worker and receive its result within the plan's limits.
Remarks: Record which checks passed and which operations still need verification.
```

[Compile-Implementer](Compile-Implementer.toml) · [Tool contract](templates/tool-contract.md)

### Main Harness

```text
Name: Main
Responsibility: Dispatch workers, monitor jobs and limits, and carry out the
  Search-Scheduler's decisions within the approved plan.
LLM spec: Monitor
Suggested Inputs: The goal prompt passes the pinned search plan, crew README,
  session state, and references to runner tools, evidence, and outputs.
Outputs: The orchestration history, dashboard, and operational closeout. Publish
  the Scheduler's decisions and findings with their rationale and evidence links.
Core concern: Check the revision, permissions, capacity and reserves before
  admission. Return stale or infeasible decisions to the Scheduler with the
  constraint. Enforce hard cutoffs and reconcile work on restart.
Remarks: The primary session owns the goal. It launches or reconnects to the
  named Main agent, relays human decisions, and receives Main's closing report.
```

[Main agent](templates/Main.toml) · [Goal prompt](templates/main-start.md)

### Iterative Workers

```text
Name: Search-Scheduler
Responsibility: Make research decisions under the approved search strategy.
  Generate ideas, set priorities, promote or prune candidates, select finalists,
  and decide when further exploration is no longer scientifically justified.
LLM spec: Analyzer
Suggested Inputs: For development, the plan, archive, queue, available resources
  and permitted development evidence. Use the plan's state design and consider
  MCTS when the representation is open and it helps select the next branch.
Outputs: Decisions tied to the input revision, with queue or search-state
  changes, parent IDs, rationale and evidence. Supply research recommendations
  for human steering and the scientific findings for the closing report.
Core concern: The queue determines where we spend the next evaluation. Use a
  proxy or short prefix for performance rejection only under a calibrated rule.
Remarks: Keep a route to full evaluation for new mechanisms and audit a sample
  of rejections. A failed build leaves the underlying idea open.
```

[Search-Scheduler](templates/search-scheduler.toml) · [Proxy and prefix evaluation](auto_search_design.md#speed-up-evaluation) · [Hyperband](https://jmlr.org/papers/v18/16-558.html)

```text
Name: Solution-Planner
Responsibility: Given a Solution Idea, generate the detailed implementation plan.
LLM spec: Analyzer
Suggested Inputs: The idea, its parents and their source, allowed changes,
  and intended comparison.
Outputs: A solution implementation plan naming the code to reuse, intended
  changes, and offline checks that exercise the changed mechanism.
Core concern: Reuse existing code and resources for consistency.
Remarks: Specify which feedback each stage may use and whether the variant is a control.
```

[Solution-Planner](templates/solution-planner.toml) · [Build and run handoffs](templates/build-run-handoffs.md)

```text
Name: Solution-Implementer
Responsibility: Implement the solution following the solution implementation plan.
LLM spec: Implementer
Suggested Inputs: The accepted implementation plan, parent source, and assigned
  variant directory.
Outputs: The entrypoint, adjacent variant descriptor, recoverable source and
  dependencies, check results, and instructions for launching the evaluation.
Core concern: Verify the plan's eligibility rules and identify any diagnostic
  control. For a MetaWeft campaign, verify both specified memory pipelines.
Remarks: Preserve failed builds before repair and verify the changed source. If the
  repair allowance runs out, Main releases the build lane.
```

[Solution-Implementer](templates/solution-implementer.toml) · [Variant and run records](../Research_Workflow.md#variant-and-run-records) · [AIDE](https://github.com/WecoAI/aideml/blob/main/aide/agent.py)

```text
Name: Solution-Executor
Responsibility: Launch or recover an admitted run through the verified runner.
LLM spec: Monitor
Suggested Inputs: The verified variant, run ID, reservation, runner invocation,
  and evaluation protocol. For confirmation, pass the frozen reference to the runner.
Outputs: Return the launch receipt immediately. The runner supplies completion
  status, coverage, costs, and evidence. Report exceptions to Main.
Core concern: Let the runner monitor long jobs. After an ambiguous launch, check
  the durable run ID against active jobs and receipts before attempting a relaunch.
Remarks: Preserve partial work and record why it stopped. Recover only from a
  verified boundary that restores the evaluation position and all required state.
```

[Solution-Executor](templates/solution-executor.toml) · [Run and recovery handoffs](templates/build-run-handoffs.md) · [AWS retry guidance](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

## The orchestration

### Pre-launch Compilation

`Compile-Planner` and `Compile-Implementer` take the agreed search plan and the blueprint, then draft and build the crew in order. Bind the chosen benchmark's task selection, evaluation unit, scorer, feedback, state/reset rules and runner. Start with offline checks for the actual selection, evidence access, source snapshots, worker bindings, and output routing. Charge any required live smoke test to the plan. [Compilation entry point](compile_plan.md) · [Tool contract](templates/tool-contract.md)

Pass each worker a fresh context containing the evidence it may use. The host or runner enforces access because subagents inherit parent permissions. Give the candidate only the inputs and feedback the benchmark protocol permits. Keep evaluator-only details and reference solutions outside its context and state. Set aside unseen confirmation evidence before search. [Codex subagents](https://developers.openai.com/codex/subagents/) · [MLAgentBench](https://github.com/snap-stanford/MLAgentBench)

### Main

I submit the compiled `main-start.md` in the primary session. It launches `Main` with the campaign inputs filled in. Based on the Search State, `Main` can

- **Launch Search-Scheduler** when the queue needs work, development evidence changes, or a research decision is due. Return completed poor results, actual coverage of pruned runs, and constraints on admission. The Scheduler selects the next work and supplies its rationale. Main validates and records the decision before dispatch.
- **Launch Solution-Planner and Solution-Implementer in a row** for one idea. For coding consistency, finish its build or bounded repair before starting another. If a harness or scoring defect affects a comparison, hold it and revalidate the evidence after an authorized repair. [Agent handoffs](https://www.anthropic.com/engineering/multi-agent-research-system) · [Multi-agent failure study](https://arxiv.org/abs/2503.13657)
- **Launch Solution-Executor** when a verified variant is ready and resources are available. For promotion from a completed prefix, start at the declared initial state unless extension was separately verified.
- **Close exploration** on the Scheduler's research stop or a hard cutoff in the plan. Apply the finish-or-stop rule to active work. The Scheduler selects eligible finalists from development evidence under the agreed rule. Before confirmation, Main records the freeze of finalists, reference, source, settings and matched evaluation protocol, then admits the frozen runs against the reserve. Label repetitions on inspected tasks as exposed replication. [Finalist freeze](templates/finalist-freeze.md)

Independent evaluations can run in parallel with planning and implementation. The plan sets worker capacity, including Main's thread, and any physical provider-request limit covering chat, embeddings, and retries. Isolate independent evaluations. For stateful streams, preserve order and complete the required updates before advancing. For fresh model-based repetitions, disable replay. In MetaWeft, use `no_cache` and record the session cache path. [Cache contract](../../MetaWeft/service/llm/README.md#response-cache)

If the agreed plan needs to change, I want the Scheduler's research recommendation and evidence together with Main's account of the effect on ongoing work. Main holds the affected action and the primary session relays my decision. Main can continue independent authorized work and records which runs an approved revision governs. [Human–AI interaction guidelines](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/)

At the end, Main dispatches a separate Search-Scheduler closeout assignment with the decision history and only the results released for reporting. The Scheduler delivers the performance–cost shortlist, interpretation, uncertainty, negative findings, evidence gaps and next research decision. Keep confirmation outcomes out of development assignments. Any later use for development requires a new unseen partition for a further confirmation claim. Main publishes the Scheduler's conclusions with the counts proposed and evaluated, actual coverage, reconciled costs, and stopping record, then returns the report to the primary session. [Human report template](templates/human-report.md)

## Future Works

Deferred at this version, but I want to keep these ideas for future designs. A dedicated results analyzer could help the Search-Scheduler propose new ideas. Crew profiling could also guide a later recompilation. [Future works](future_works.md)
