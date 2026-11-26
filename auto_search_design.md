# Auto Search Design

## Introduction

Fundamentally, people have goals they want to achieve. We want to use scientific approaches to improve the process of finding valid, high-quality solutions. We can characterize this problem using $G0$ and $G1$ below.

$G0$: The underlying objective: we have a goal and need to find an artifact that achieves it.

$G1$: A practical formulation: we assume a predefined verifier or scorer $M(\cdot)$ that judges the correctness or quality of a solution. We then design or search for an artifact $A$ that produces a solution $A(t)$ for each task instance $t$, with the objective of maximizing $M(A(t))$.

The gap between $G0$ and $G1$ depends on how well $M(\cdot)$ reflects the true intention behind $G0$. In this article, we mainly focus on $G1$.

In computer science and problem solving, we can view the search for a suitable $A$ as an iterative process. At each iteration $k$, we:

- Propose a new candidate $A_k$ based on the information available so far.
- Evaluate $A_k$.

Given limited time and computational resources, a key design question is how to carry out these steps efficiently.

With the rapid growth in AI capabilities, workflows have changed dramatically. AI is currently powerful and reliable at executing tasks with specific, step-by-step guidelines, and even without guidelines for tasks that rely on common knowledge. AI is also capable of proposing new ideas and directions, but it may lack reliable end-to-end execution capabilities for complex problems under limited computational resources. This raises a few critical issues:

- **Communication and Harnessing AI:** How should tasks be divided between AI and me? How can we break down the exploration process so that I can reliably track its progress and use my experience to guide further exploration while minimizing the effort needed to communicate with AI?
- **Efficiency and Robustness:** How can we reduce AI costs, improve search efficiency, and make reliable progress as we invest more computational resources and time?

To summarize, the design should optimize four core aspects:

- **Computational efficiency per search iteration**, including candidate solution generation and evaluation.
- **Effectiveness of candidate solution generation**, reflected in the number of iterations needed to find high-quality solutions.
- **AI-human collaboration**, including task division and standardized AI outputs, so that we work effectively as a team while minimizing the attention I need to devote to the process.
- **AI execution efficiency and robustness**.

### Search Objective and Architectural Boundary

Each campaign defines the candidate artifact, eligible designs, controls, and benchmark used to judge them. Search may combine changes that improve the complete system. Mechanism ablations can follow once promising systems emerge. Making claims about the search method itself would require a separate evaluation.

Maintain a shortlist of promising performance–cost tradeoffs. Each search plan specifies the metric or constraint that guides selection from this frontier. Track discovery spending separately from the cost of operating a candidate. Treat the frontier as provisional when measurements are noisy, and report the best observed designs within the explored scope and budget.

### MetaWeft campaign profile

In a MetaWeft campaign, the artifact $A$ learns how to adapt across an ordered task stream. Evaluation can be slow and noisy, and retrieval, adaptation, and post-task updates are interdependent. Compare cumulative task reward and total operating cost over the declared stream, including retrieval, adaptation, execution, updates, embeddings, and retries. Record task order, initial memories, reset boundaries and information available at each stage. [Project proposal](../../refs/Meta_skill_Library.pdf)

Eligible MetaWeft designs must preserve separate task and adaptation memories, each with its own preparation and post-task update pipeline, as described in the [concrete design](../designs/ACE_adapt_ReMe_task_design.md). Their representations, retrieval, adaptation, evidence selection, updates, and execution/context policies remain open within the declared search scope. Reference baselines and diagnostic ablations may disable components; they are controls rather than eligible final designs.

## Preliminaries

**Search scope:** The range of the solution space to be explored, including which components may change and which remain fixed.

**Candidate solution generation strategy:** How new candidate solutions are generated.

**Search session:** One bounded search campaign governed by a recorded plan, evidence protocol, and resource limits.

**Variant:** An implemented candidate with its own identity and lineage. A variant can have multiple evaluation runs.

**Run:** One recorded evaluation attempt of a variant. Each run has a unique identity and preserves the exact implementation and settings used, including any independently initialized streams within it.

## Outer Loop: General AI-Human Iterations

The outer loop is an iterative process. We will discuss its major steps, the *AI* and *Human* roles, and the main intermediate *documents*. Ultimately, *AI* should handle everything once the human specifies $G0$. At the current stage, however, human involvement helps improve search efficiency.

### Search Planning

- **Input:** Permitted development evidence, previous decisions, human insights, and relevant literature and implementations.
- **Output:** A concrete search plan and reviewable prompts, skills, and supporting tools prepared by the *AI*.

The *Human* specifies priorities and constraints. The *AI* analyzes existing evidence, proposes directions, and prepares the setup. The *Human* reviews it and makes the final decision on the search plan. The plan covers the following core aspects:

- The **objective**, benchmark and authoritative evaluator, evaluation unit (for example, an independent case or an ordered stream), performance and cost metrics, and selection rule.
- The **search scope**, starting variants and their source provenance, and fixed components.
- **Candidate generation strategy**, including how new candidate solutions are proposed:
    - The state organization or search algorithm when prescribed. When the plan leaves the representation open, the Search-Scheduler may adopt Monte Carlo tree search (MCTS) state if it can explain which branch decision the tree helps under the agreed strategy. Otherwise an idea archive and ranked queue suffice. [Crew state design](executor_crews.md#states)
    - How new candidates are proposed, and how new results guide future proposals or the prioritization of pending tasks.
- **Evaluation efficiency**, including strategies such as:
    - Proxy evaluations that assess modules independently and filter out low-quality module designs without global evaluation.
    - Efficient probing and filtering of complete solutions.
    - Adaptive evaluation strategies that reliably assess the performance metrics in the **objective** without fully evaluating all samples and scenarios.

The plan also specifies other important information:

- **Paths and rules** covering required tools, verified launcher and recovery capabilities, output locations, and preflight checks.
- **Meta-information** about resources and stopping conditions, including:
    - Total search spending and time limits, available resources, worker concurrency, applicable provider-request and retry limits, and an allowance reserved for confirmation and reporting.
    - Stopping conditions, expected outputs, and decisions that would require changing the agreed scope or protocol.

Numerical budgets, task partitions, repetition counts, models, and thresholds belong in each concrete plan. Follow [Research Workflow](../Research_Workflow.md) for variant descriptors, run provenance, and experimental integrity. Record plan revisions and which subsequent runs they govern.

### Auto Search

- **Input:** The agreed search plan and prepared setup.
- **Output:** Preserved implementations and execution evidence, a performance–cost shortlist, hierarchically structured dashboards, and analysis with limitations and next steps.

The typical pipeline is:

- The *AI* snapshots the agreed setup and verifies inputs, feedback boundaries, output routing, and applicable offline checks before budgeted live checks and experiments.
- The *Search-Scheduler* decides what to propose, prioritize, promote or prune using permitted development evidence. *Main* records those decisions, admits feasible work and dispatches the planning, build and evaluation workers. A stale or infeasible decision returns to the Scheduler with the changed state or constraint.
- The *Search-Scheduler* decides when to stop exploration on research grounds and selects finalists under the agreed rule. *Main* enforces hard cutoffs, records the freeze and uses the reserved allowance for the planned confirmation.
- In a separate closeout assignment, the *Search-Scheduler* uses results released for reporting to deliver the shortlist, interpretation, uncertainty, limitations and next research decision. *Main* attaches verified coverage, costs and stopping status, publishes the report and relays it to the primary session.
- The *Human* reviews the results and decides the next research direction.

Execution proceeds autonomously within the agreed boundaries, including routine repairs and retries covered by the plan. Changes to the objective, scope, evidence protocol, or resource limits return to the *Human*. A session may end without an improvement; preserve what it established and why further work was stopped.

### Evaluation and Confirmation

**Separate exploration from confirmation:** Repeated search on the same tasks can [overfit the evaluation](https://jmlr.org/papers/v11/cawley10a.html). Reserve unseen confirmation tasks before search and keep them outside development. Fix the selected designs and evaluation settings before confirmation. If its results guide further changes, they become development evidence and we need new confirmation tasks. Fresh runs on previously inspected tasks do not restore their unseen status.

**Control feedback access.** The candidate receives the observations and feedback specified by the benchmark protocol. Keep evaluator-only information outside its context and state. For a MetaWeft campaign, this permits task/environment observations and the declared post-task scalar reward, with memory evolving under the frozen design. Proposal and build assignments receive only permitted development evidence. Give the Scheduler released confirmation summaries only in its separate closeout assignment.

**Repeat matched evaluations.** Match task selection, scorer, feedback, initialization and budgets except for the intended differences. Use the plan's unit of replication and report uncertainty for noisy measurements. For independent cases this can be a matched case set. For evolving-memory systems, repeat whole ordered streams with fresh calls and independently initialized memory. Once we find promising systems, use matched ablations to investigate which mechanisms explain the gains.

## Various Tricks Here and There

### Speed Up Evaluation

**Proxy evaluation of individual modules.** Intermediate proxy evaluations can diagnose weaknesses and prioritize candidates when end-to-end performance is slow to measure. Record what each proxy measures, how its data was obtained, its blind spots, and its observed relationship to full evaluation outcomes. For instance, the retrieval accuracy of a frozen memory bank measures only one component of a stateful candidate. Use a proxy for performance rejection only after establishing that it is informative for the candidate family. Preserve a route to full evaluation for substantially different mechanisms that the proxy may not measure.

**Adaptive end-to-end evaluation.** A campaign may use correctness checks, module proxies, matched case subsets or stream prefixes, and complete evaluations as successive stages. For instance, a stateful candidate can perform poorly on a prefix and benefit later from accumulated experience. Before enabling performance-based pruning, backtest the proposed rule on representative completed development runs and examine ranking reversals and false rejections of eventual winners. Until calibration supports it, use early results for prioritization.

The plan specifies a matched reference, minimum coverage that exercises the intended mechanism, and an uncertainty margin. Keep the reference and rule fixed within each comparison stage. Periodically evaluate some rejected and substantially different candidates completely to check whether pruning remains useful. Record pruned runs as partial evidence with their actual coverage and stopping reason. Each campaign must establish the predictive value of its early measurements. [Hyperband](https://jmlr.org/papers/v18/16-558.html)

Verify recovery of an interrupted run and extension of a completed short evaluation separately with the chosen runner. Until extension is validated, evaluate a promoted candidate from its declared initial state and include that work in the budget.

### Choosing the Search Scope and Candidate Solution Generation Strategy

We can focus on failure cases and summarize common failure patterns, then propose potential remedies. These insights can guide decisions about the search scope and candidate solution generation strategy.

Also retain complementary successes, simpler alternatives, and useful performance–cost tradeoffs as possible parents. Each proposal identifies its parent variant or variants, supporting observation or source, hypothesized mechanism, and intended changes. Small controlled changes help interpretation; coupled changes are appropriate when improving a complete system. A failed implementation is not sufficient evidence against the underlying idea.

Maintain a small archive rather than always branching from the latest winner. [GEPA](https://arxiv.org/abs/2507.19457) combines lessons from complementary candidates, while [Darwin Gödel Machine](https://arxiv.org/abs/2505.22954) explores an archive of agent designs. These motivate preserving alternative branches here; the campaign selects its own proposal strategy without requiring either framework.

### Literature for Search Planning

We can combine human insights and AI suggestions to develop the search plan. Use literature and open-source projects to propose mechanisms, with links explaining which ideas are borrowed and which conclusions remain hypotheses. Check the closest related work for promising directions before investing heavily in publication claims.

For example, [MemSkill](https://arxiv.org/abs/2602.02474) evolves skills for constructing and updating memory. MetaWeft's focus on learning how to adapt retrieved task knowledge needs a precise comparison with such work. Distinguish similarities in terminology from differences in the learning target, feedback, and evaluation setting.

### Token Efficiency

- Whenever possible, create reusable code or scripts for tests instead of relying on AI to generate and run them on the fly.
- Match models and reasoning effort to the work. Use more capable models for difficult analysis and design, and cheaper models for routine work when checks establish adequate quality. Record changes to models inside the evaluated candidate as experimental changes.
- Use exact-response caching for debugging or repeated design checks when appropriate. For fresh stochastic repetitions, disable replay. Campaigns using the MetaWeft LLM service use its default `no_cache` and record the mode and session path. [Cache contract](../../MetaWeft/service/llm/README.md#response-cache)

### Execution Budgets and Recovery

Use reusable tools to enforce spending, deadlines, worker capacity, and applicable physical-request and retry limits. Account for proposal and coding-agent work, evaluation, repair, and reporting, including embeddings and retries when used. Distinguish newly incurred search spending from the full operating cost of the candidate, identify any response-cache reuse, and mark missing measurements as unknown. Account for in-flight commitments before admitting further exploration while preserving the reserved confirmation and reporting allowance.

Separate implementation errors, infrastructure failures, completed poor results, and deliberate pruning. Preserve failed attempts before repair, and verify changed implementations before comparing them. [AIDE's search implementation](https://github.com/WecoAI/aideml/blob/main/aide/agent.py) distinguishes drafting, debugging, and improvement and bounds debugging depth; this is a useful pattern for preventing unbounded repair loops.

Resume only through a validated path that restores the evaluation position and all state required by the chosen protocol. For MetaWeft this includes both memories at the same committed task boundary. Link attempts and retain their total costs. Stop admitting work when it would exhaust the reserved allowance or exceed the deadline, and finish or stop active work according to the plan while preserving evidence. A stopped or incomplete evaluation must remain visibly distinct from a completed evaluation containing unsolved tasks.

### Parallel Computation

Run independent candidates, cases or independently initialized streams in parallel when the plan and infrastructure permit it. Keep tasks sequential within each evolving-memory stream and complete its updates before advancing. Isolate writable candidate and benchmark state, checkpoints, and outputs. Enforce global worker limits and any physical provider-request limits across subordinate workers and retries.

### Profiling and Detailed Logging for System Improvement

Each compiled crew pins the [shared recorder](templates/harness_profile.py). Its trusted host records Main and all work Main controls in `raw_logs/auto_explore/<session_id>/search/profile.sqlite3`. Propagate the parent operation ID across every dispatch, including nested agents, tools, runner jobs, and future compiler calls. Capture Main's own turns and actions. Use the same contract for new actors and stages. The host owns the profile and limits raw replay to authorized readers. Workers receive only their permitted evidence views.

#### Profile v1

The host opens `Recorder(path)` in the existing raw search directory. Call `start(operation_id, at, **data)` before dispatch and `finish(operation_id, at, **data)` when the outcome is observed. For native host activity, ingest ordered observations with their original identities and times. Each call commits one event. Use a durable, session-unique operation ID for each attempt and keep the original UTC timestamp and data on redelivery. After restart reconcile unfinished work with its source. A retry gets a new ID and links to the previous attempt.

| Event | Required data and meaning |
| --- | --- |
| Start | `session`, `crew` and `plan` identify the session and exact active revisions. Supply `parent`, `retry_of` (null when absent), actual `actor`, `stage`, operation `kind`, I/O capture `source`, cost `owner` (`search` or `candidate`), and `input`. The single root uses kind `main`. Use `agent_turn` for a host turn and `model_call` for an observed model request, including each physical retry. Both require `model` and `settings`. Other kinds and all actor and stage names are open. |
| Finish | Supply `status` (`succeeded`, `failed`, or `cancelled`), observed `output`, and `metrics`. An unmatched start is unfinished. Preserve failure evidence and elapsed time even when usage is missing. |
| Evidence | Each input, output, model and settings object contains one of `{"inline": <JSON>}`, `{"ref": "<durable reference>"}`, or `{"unavailable": "<reason>"}`. Preserve the actual ordered messages, tool arguments, and returned content at the indicated boundary. Use sources such as `host_turn`, `tool`, `assignment` and `provider`. Explain withheld or unobservable content. Resolve file references relative to the raw session directory and retain the identified content and its access restrictions across resume. |
| Measurements | Model calls and turns report `input_tokens`, `output_tokens`, `credits`, and `provider_charge`. Each measurement contains either an `unavailable` reason or a numeric `value`, `unit` and `scope`. Use `tokens`, `credits` or an uppercase three-letter currency code for these units. Use `operation` for an attributable measurement, `inclusive` for a rollup, and `account` for an account observation such as weekly quota remaining. For weekly quota remaining, use `weekly_quota_remaining` with unit `percent` when reported as a percentage. Record `cached_input_tokens` when measured and mark completed-response replay with `cache_hit: true` in the finish data. |

Use `events(path)` for read-only replay. It yields `seq`, `operation_id`, `phase`, `at` and `data` in committed observation order. Join start and finish by operation ID for stage navigation and durations. Compute session elapsed time from the root. For spending, count each physical charge once, group by owner and unit, and show measured coverage. Keep inclusive totals and account observations out of per-operation sums. If two sources observe the same charge, designate one as its accounting source.

The SQLite `user_version` identifies the format. Extend v1 with optional fields. Preserve v1 replay against the [frozen fixture](tests/fixtures/harness_profile_v1.sql) when introducing a new version. Pre-standard sessions keep their native evidence. Validate a profile from the workspace root with `python3 docs/auto_search_designs/templates/harness_profile.py validate <profile.sqlite3>`. Validation checks recorded events and reports unfinished operations. The [compile readiness check](compile_plan.md) verifies capture coverage against an independent observation of the harness.

## Logs

- Preserve search trajectories and benchmark trajectories separately, with links between proposals, variants, runs, prompts, and decisions.
- Preserve an adjacent variant descriptor and recoverable run snapshots, including source dependencies, resolved settings, task selection, and any order or state relevant to the evaluation. [Research Workflow](../Research_Workflow.md#variant-and-run-records)
- Generate measurements and dashboards from preserved run artifacts. Show coverage, completion, failures or degradation, repetitions, uncertainty, protocol identity, and cost coverage alongside scores. Report how many variants were proposed and evaluated, distinguish discovery maxima from confirmation results, and retain negative findings.
- Record observations, interpretations, limitations, and next actions separately. Preserve why an idea was rejected and under which conditions, so later agents can decide whether new evidence justifies revisiting it.
- Maintain hierarchical summaries linking to original evidence, the performance–cost shortlist, and remaining ideas. Keep prior report versions and record the stopping reason and outstanding evidence gaps.

### Detailed Paths

All paths below are relative to the workspace root, from which commands are launched. These conventions apply to future search sessions; some directories and reporting tools are still proposed. Preserve historical artifacts where they are and index them by reference without rewriting their evidence.

| Path | Responsibility |
| --- | --- |
| `docs/auto_search_prompts/<session_id>/` | Outer-loop prompts and planning exchanges, prepared outside bounded search execution. |
| `auto_explore/<session_id>/plan.md` | The agreed search plan. Preserve approved revisions and their applicability rather than silently changing the basis of earlier runs. |
| `auto_explore/<session_id>/state.json` | Main's record of the Scheduler's queue and optional strategy state, variant/run identities, lineage, status, and authoritative evidence links. |
| `auto_explore/<session_id>/decisions.md` | Scheduler-authored research decisions, observations, interpretations, limitations and next actions. Main records their source and any human steering. |
| `auto_explore/<session_id>/prompts/` | Snapshots of the prompts, skills, and agent instructions used for search. |
| `auto_explore/<session_id>/variants/<variant_id>/` | Candidate implementation, entrypoint, and adjacent `<entrypoint-stem>.variant.json` descriptor, including parent and shared dependencies. |
| `auto_explore/<session_id>/runner/` | Session-specific orchestration and evaluation integration. |
| `auto_explore/<session_id>/dash.md` and `auto_explore/<session_id>/summary.md` | Generated session views referencing run evidence and decision records. |
| `raw_logs/auto_explore/<session_id>/runs/<run_id>/` | Raw run evidence, recoverable source/configuration snapshots, task selection, applicable order, state and checkpoints, and official evaluations. |
| `raw_logs/auto_explore/<session_id>/search/` | Search-agent traces, execution records, budget accounting, and archived setup/report versions. |
| `raw_logs/auto_explore/<session_id>/cache/llm.sqlite3` | Session-local response store for campaigns using the workspace LLM service. Record the resolved mode and path for those runs. |
| `auto_explore/index.json` | Generated cross-session index linking sessions, variants, and runs to authoritative evidence. Any displayed metrics derive from those artifacts. |
| `auto_explore/to_explore.json` | Coordinator-maintained ideas, rationale, status, and lineage. Generate `auto_explore/to_explore.md` from it. |
| `auto_explore/summary.md` | Generated cross-session overview of explored ideas, performance–cost alternatives, evidence limits, and links to details. |

Main alone commits shared session state and publishes shared indexes. Candidate workers write only to their assigned variant/run locations and any configured session response store. Serialize shared-index updates across concurrent sessions. This avoids competing edits and keeps copied summary metrics subordinate to their original evidence.

### Requirements

- During automated search execution, filesystem writes stay within `auto_explore/` or `raw_logs/auto_explore/`, respecting the ownership above. Treat all other directories as read-only. Outer-loop prompt preparation occurs before this bounded stage; the search uses its copied setup.
- Session-local dashboards explicitly specialize the repository's general `res/` reporting convention. Develop shared workspace utilities in `tool/` outside bounded search execution; session-only runner code belongs with its session. This blueprint does not require relocating historical code or reports.
- Keep benchmark inputs, scorers, confirmation evidence, and the agreed evaluation contract protected from candidate modification, even when copied inside an allowed tree. Record harness repairs and revalidate affected comparisons; changing the evaluator must not silently improve a candidate's score.
- Verify that the chosen runner routes native outputs, temporary files, runtime caches and reports into the approved trees while preserving benchmark behavior and source snapshots. Supply a session-local integration if required.
- When using the MetaWeft LLM service, override the response-cache path with the session-local path above, even in `no_cache` mode, which still stores responses. Isolate mutable memory and database namespaces between independent runs where applicable.
- Verify the planned development selection, protected confirmation access, output routing and any recovery or continuation capabilities needed from the benchmark runner. Complete applicable offline and budgeted live preflight checks before relying on them for search.
