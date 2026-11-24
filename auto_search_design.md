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

The following is a blueprint tailored to the current project.

### Specific Challenges of the MetaWeft Setting

In our current project, we want to design the MetaWeft system to use self-evolving knowledge about how to adapt, improving performance across a sequence of tasks. Ultimately, finding an effective design based on this idea could lead to an interesting research paper.

However, we have observed a few challenges:

- **Extremely slow and noisy evaluation:** In the AppWorld benchmark, even with the subsampled dataset named `8h`, it takes roughly 3–8 hours to finish a run, and the variance is large even when the LLM temperature is set to 0.
- **Vast search space with correlated modules:** Memory structure, memory retrieval and adaptation pipelines, and post-task memory updates are discrete design factors, some of which are highly correlated.

### Search Objective and Architectural Boundary

The priority is to find strong MetaWeft systems. Search may combine changes that improve the complete system; mechanism ablations can follow once promising systems emerge. The automated search process is a research tool here. Making claims about the search method itself would require a separate evaluation.

In MetaWeft, the artifact $A$ operates on an ordered task stream with evolving memory. Its evaluation therefore depends on the task order, initial memory, reset boundaries, and information available at each stage. Following the [project proposal](../../refs/Meta_skill_Library.pdf), compare cumulative task reward and total operating cost over the declared stream, including retrieval, adaptation, execution, memory updates, embeddings, and retries. Track the cost of discovering the system separately from the cost of operating it.

Maintain a shortlist of promising performance–cost tradeoffs. Each search plan specifies the metric or constraint that guides selection from this frontier. Treat the frontier as provisional when measurements are noisy, and report the best observed designs within the explored scope and budget rather than claiming a global optimum.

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

- The **objective**, performance and cost metrics, and rule for selecting promising systems.
- The **search scope**, starting variants and their source provenance, and fixed components.
- **Candidate generation strategy**, including how new candidate solutions are proposed:
    - How the overall search space is organized, potentially as a tree structure.
    - How new candidates are proposed, and how new results guide future proposals or the prioritization of pending tasks.
- **Evaluation efficiency**, including strategies such as:
    - Proxy evaluations that assess modules independently and filter out low-quality module designs without global evaluation.
    - Efficient probing and filtering of complete solutions.
    - Adaptive evaluation strategies that reliably assess the performance metrics in the **objective** without fully evaluating all samples and scenarios.

The plan also specifies other important information:

- **Paths and rules** covering required tools, verified launcher and recovery capabilities, output locations, and preflight checks.
- **Meta-information** about resources and stopping conditions, including:
    - Total search spending and time limits, available resources, worker and provider-request concurrency, retry limits, and an allowance reserved for confirmation and reporting.
    - Stopping conditions, expected outputs, and decisions that would require changing the agreed scope or protocol.

Numerical budgets, task partitions, repetition counts, models, and thresholds belong in each concrete plan. Follow [Research Workflow](../Research_Workflow.md) for variant descriptors, run provenance, and experimental integrity. Record plan revisions and which subsequent runs they govern.

### Auto Search

- **Input:** The agreed search plan and prepared setup.
- **Output:** Preserved implementations and execution evidence, a performance–cost shortlist, hierarchically structured dashboards, and analysis with limitations and next steps.

The typical pipeline is:

- The *AI* snapshots the agreed setup and verifies inputs, feedback boundaries, output routing, and applicable offline checks before budgeted live checks and experiments.
- The *AI* iteratively proposes, implements, checks, and evaluates candidate solutions. Proposal, implementation repair, and scientific evaluation remain distinguishable activities.
- The *AI* allocates further evaluation to promising or informative candidates and completes the planned confirmation of frozen finalists using the reserved allowance.
- The *AI* summarizes observations, interpretations, uncertainty, and unresolved questions, with links to the evidence and a reasoned stopping decision.
- The *Human* reviews the results and decides the next research direction.

Execution proceeds autonomously within the agreed boundaries, including routine repairs and retries covered by the plan. Changes to the objective, scope, evidence protocol, or resource limits return to the *Human*. A session may end without an improvement; preserve what it established and why further work was stopped.

### Evaluation and Confirmation

**Separate exploration from confirmation:** Repeated search on the same tasks can [overfit the evaluation](https://jmlr.org/papers/v11/cawley10a.html). Reserve unseen confirmation tasks before search and keep them outside development. Fix the selected designs and evaluation settings before confirmation. If its results guide further changes, they become development evidence and we need new confirmation tasks. Fresh runs on previously inspected tasks do not restore their unseen status.

**Control feedback access:** The search agent can analyze permitted development evidence. The task-solving agent follows the experiment's feedback rules: in the current MetaWeft setting, it can use task/environment observations and permitted post-task scalar reward, while evaluator details and reference solutions stay outside its prompts and memory. Memory may still evolve during confirmation under the fixed design.

**Repeat matched evaluations:** Since evaluation is noisy and tasks share evolving memory, we should repeat whole task streams with fresh model calls and separate memory. Match task selection and order, initialization, feedback, models, and budgets except for the intended differences, and report uncertainty across repetitions. Once we find promising systems, use matched ablations to investigate which mechanisms explain the gains.

## Various Tricks Here and There

### Speed Up Evaluation

**Proxy evaluation of individual modules:** End-to-end performance is our standard for judging overall improvement, but it is slow to measure. Intermediate proxy evaluations can diagnose weaknesses and prioritize candidates. Record what each proxy measures, how its data was obtained, its blind spots, and its observed relationship to full-stream outcomes. Use a proxy for performance rejection only after establishing that it is informative for the candidate family. Preserve a route to full evaluation for substantially different mechanisms that the proxy may not measure.

For example, the existing [retrieval benchmark](../../evaluations/appworld_mem_retrieval/README.md) uses a frozen memory bank and positives derived from successful trajectories. Better retrieval scores there do not establish better adaptation, learning from failures, or downstream performance with evolving memory.

**Adaptive end-to-end evaluation:** A campaign may use correctness checks, module proxies, matched task prefixes, and complete streams as successive evaluation stages. A memory design can initially perform poorly and benefit later from accumulated experience, so matching the prefix alone does not justify rejection. Before enabling performance-based pruning, backtest the proposed rule on representative completed development runs and examine ranking reversals and false rejections of eventual winners. Until calibration supports it, use early results for prioritization rather than performance rejection.

The plan specifies a matched reference, a minimum horizon that exercises the intended mechanism, and an uncertainty margin. Keep the reference and rule fixed within each comparison stage. Periodically evaluate some rejected and substantially different candidates completely to check whether pruning remains useful. Record pruned runs as partial evidence with their actual coverage and stopping reason, without presenting prefix scores as full-stream scores. [Hyperband](https://jmlr.org/papers/v18/16-558.html) motivates adaptive resource allocation, but its results do not establish the predictive value of MetaWeft prefixes or a universally tightening threshold.

Verify continuation support before counting on incremental evaluation savings. The current [MetaWeft recovery contract](../../MetaWeft/experiment/appworld/README.md#recovery) restores failed runs from committed task boundaries using their saved source, settings, and task selection. It does not extend a completed short run into a longer one. Until such continuation is separately validated, evaluate a promoted candidate from its declared initial state and include that work in the budget.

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
- Use exact-response caching for debugging or repeated design checks when appropriate. Keep MetaWeft's default `no_cache` for fresh stochastic repetitions. Record the mode and path using the [cache contract](../../MetaWeft/service/llm/README.md#response-cache); a replay reuses an earlier sample even at nonzero temperature.

### Execution Budgets and Recovery

Use reusable tools to enforce spending, deadlines, worker and physical-request limits, and bounded retries. Account for proposal and coding-agent work, evaluation, repair, embeddings, retries, and reporting, with unavailable usage marked unknown. Distinguish newly incurred search spending, response-cache reuse, and the full operating cost represented by a candidate's workflow. Account for in-flight commitments before admitting further exploration while preserving the reserved confirmation and reporting allowance.

Separate implementation errors, infrastructure failures, completed poor results, and deliberate pruning. Preserve failed attempts before repair, and verify changed implementations before comparing them. [AIDE's search implementation](https://github.com/WecoAI/aideml/blob/main/aide/agent.py) distinguishes drafting, debugging, and improvement and bounds debugging depth; this is a useful pattern for preventing unbounded repair loops.

Resume only through a validated path that restores task position and both memory states coherently. Link attempts and retain their total costs. Stop admitting work when it would exhaust the reserved allowance or exceed the deadline, and finish or stop active work according to the plan while preserving evidence. A stopped or incomplete evaluation must remain visibly distinct from a completed evaluation containing unsolved tasks.

### Parallel Computation

Run independent candidates or independently initialized streams in parallel when the plan and infrastructure permit it. Keep tasks sequential within each evolving-memory stream and complete its updates before advancing. Isolate writable memory, benchmark state, checkpoints, and outputs. Enforce global worker limits separately from physical provider-request concurrency, including subordinate workers and retries; per-agent limits alone do not bound the whole session.

### Profiling and Detailed Logging for System Improvement

Treat the overall system design as a process of continual improvement rather than a one-time effort. Use consistent rules or scripts to record the timing and performance of the system itself. Typical items to log include:

- Timestamps, model settings, token usage, and coding-agent credit costs for each operation. Record the API costs of solving benchmark tasks separately.

## Logs

- Preserve search trajectories and benchmark trajectories separately, with links between proposals, variants, runs, prompts, and decisions.
- Follow [Research Workflow](../Research_Workflow.md#variant-and-run-records) for adjacent variant descriptors and recoverable run snapshots, including source dependencies, resolved settings, ordered tasks, initial memory, and resulting memory. Current checkout files must not redefine historical runs.
- Generate measurements and dashboards from preserved run artifacts. Show coverage, completion, failures or degradation, repetitions, uncertainty, protocol identity, and cost coverage alongside scores. Report how many variants were proposed and evaluated, distinguish discovery maxima from confirmation results, and retain negative findings.
- Record observations, interpretations, limitations, and next actions separately. Preserve why an idea was rejected and under which conditions, so later agents can decide whether new evidence justifies revisiting it.
- Maintain hierarchical summaries linking to original evidence, the performance–cost shortlist, and remaining ideas. Keep prior report versions and record the stopping reason and outstanding evidence gaps.

### Detailed Paths

All paths below are relative to the workspace root, from which commands are launched. These conventions apply to future search sessions; some directories and reporting tools are still proposed. Preserve historical artifacts where they are and index them by reference without rewriting their evidence.

| Path | Responsibility |
| --- | --- |
| `docs/auto_search_prompts/<session_id>/` | Outer-loop prompts and planning exchanges, prepared outside bounded search execution. |
| `auto_explore/<session_id>/plan.md` | The agreed search plan. Preserve approved revisions and their applicability rather than silently changing the basis of earlier runs. |
| `auto_explore/<session_id>/state.json` | Coordinator-maintained session state: variant/run identities, lineage, status, and links to authoritative evidence. |
| `auto_explore/<session_id>/decisions.md` | Research decisions, observations, interpretations, limitations, and next actions. |
| `auto_explore/<session_id>/prompts/` | Snapshots of the prompts, skills, and agent instructions used for search. |
| `auto_explore/<session_id>/variants/<variant_id>/` | Candidate implementation, entrypoint, and adjacent `<entrypoint-stem>.variant.json` descriptor, including parent and shared dependencies. |
| `auto_explore/<session_id>/runner/` | Session-specific orchestration and evaluation integration. |
| `auto_explore/<session_id>/dash.md` and `auto_explore/<session_id>/summary.md` | Generated session views referencing run evidence and decision records. |
| `raw_logs/auto_explore/<session_id>/runs/<run_id>/` | Raw run evidence, recoverable source/configuration snapshots, task order, memory states, checkpoints, and official evaluations. |
| `raw_logs/auto_explore/<session_id>/search/` | Search-agent traces, execution records, budget accounting, and archived setup/report versions. |
| `raw_logs/auto_explore/<session_id>/cache/llm.sqlite3` | Session-local response store; record the resolved cache mode and path for every run. |
| `auto_explore/index.json` | Generated cross-session index linking sessions, variants, and runs to authoritative evidence. Any displayed metrics derive from those artifacts. |
| `auto_explore/to_explore.json` | Coordinator-maintained ideas, rationale, status, and lineage. Generate `auto_explore/to_explore.md` from it. |
| `auto_explore/summary.md` | Generated cross-session overview of explored ideas, performance–cost alternatives, evidence limits, and links to details. |

The coordinator owns session state and publishes shared indexes; candidate workers write only to their assigned variant/run locations and the configured session response store. Serialize shared-index updates across concurrent sessions. This avoids competing edits and keeps copied summary metrics subordinate to their original evidence.

### Requirements

- During automated search execution, filesystem writes stay within `auto_explore/` or `raw_logs/auto_explore/`, respecting the ownership above. Treat all other directories as read-only. Outer-loop prompt preparation occurs before this bounded stage; the search uses its copied setup.
- Session-local dashboards explicitly specialize the repository's general `res/` reporting convention. Develop shared workspace utilities in `tool/` outside bounded search execution; session-only runner code belongs with its session. This blueprint does not require relocating historical code or reports.
- Keep benchmark inputs, scorers, confirmation evidence, and the agreed evaluation contract protected from candidate modification, even when copied inside an allowed tree. Record harness repairs and revalidate affected comparisons; changing the evaluator must not silently improve a candidate's score.
- Verify output routing before launching. The current [MetaWeft launcher](../../MetaWeft/experiment/appworld/launch.py) writes under `raw_logs/metaweft-<setting>-<dataset>/` and has no general output-root option. A session-local integration must route native outputs, temporary files, runtime caches, and report writes into the approved trees while preserving benchmark behavior and source snapshots. Redirecting terminal output alone is insufficient.
- Explicitly override the default workspace response-cache path with the session-local path above, even in `no_cache` mode, which still stores responses. Shared services may be reused, but mutable memory and database namespaces must remain isolated between independent runs.
- Treat contained launching and general prefix continuation as capabilities to verify or implement during setup, not as existing guarantees. Verify support for the planned development selection too: the current launcher exposes test splits. Complete applicable offline and budgeted live preflight checks before relying on these capabilities for search.
