# Compile handoff

**Summary** — Compile crew `<crew_version>` for `<session_id>` under approved plan `<revision/link>`. The change from the previous crew is `<change and reason, or initial version>`. The outstanding launch requirement is `<capability, owner, verification, or none>`.

Compile-Planner fills this as `compile-plan.md` in the assigned crew directory. Compile-Implementer builds from that revision. Keep previously used crews recoverable. [Crew design](../../docs/executor_crews.md) · [Session paths](../../docs/auto_search_design.md#detailed-paths)

| Agreed input | Binding for this crew |
| --- | --- |
| Objective and scope | `<benchmark, evaluator and evaluation unit, eligible systems, controls, parents/source, fixed components and selection rule>` |
| Search policy | `<how the Scheduler applies the approved strategy to ranking, promotion, pruning, finalist selection and stopping, plus any prescribed representation>`. If the plan leaves the representation open, bind the queue and optional, justified MCTS updates. |
| Evidence and confirmation | `<development evidence, solver feedback, finalist decision and Main's freeze record, protected confirmation reference, matched protocol and results releasable to the Scheduler's closeout assignment>` |
| Resources and intervention | `<spend, time, workers, physical requests, retries, confirmation/reporting reserve, stopping and human decision conditions>` |
| Pinned settings | `<settings_path from the compile request, SHA-256 and crew-local bindings/settings.toml>` |
| Environment | `<verified checkout, root-launched commands, capability/profile mapping to actual models and effort, writable paths, output and cache routing>` |

### Build instructions

Configure the launcher's default for the primary dialog, named Main and all four worker roles to **Approve for me** on both start and resume, independently of the operator's personal settings. On the pinned Codex CLI, pass `--approve-for-me` as the sole approval/sandbox flag. It selects `approvals_reviewer = "auto_review"`, `approval_policy = "on-request"` and the `workspace-write` sandbox. Apply narrower role-specific tool and filesystem restrictions. On reattachment, ensure each existing thread uses automatic review on its next turn. Changes to the approved plan or limits still go through human steering.

| Output | What Compile-Implementer must supply |
| --- | --- |
| `README.md` | Crew version and approved plan, role/file map, tool commands and verification status, exact workspace-root commands `python3 -B <crew_dir>/host/launch.py start` and `python3 -B <crew_dir>/host/launch.py resume` with the actual crew path filled in. |
| `host/launch.py` | Copy the [Python launcher](../runtime/launch.py) verbatim. Deliver the sibling `campaign_host.py` binding described below. |
| [main-start.md](../prompts/main-start.md) | Bound goal text the launcher submits to the primary. Bind the session ID, approved plan revision, crew version/README, state, runner, permitted evidence and output paths. Launch or reattach to Main by name, pass these inputs, relay human decisions and collect the report. |
| [Main.toml](../agents/Main.toml) | Named `Main` agent using Monitor. Check admission and hard cutoffs, commit Scheduler decisions once, return stale or infeasible work to the Scheduler, dispatch workers and publish attributed results. |
| Four worker TOMLs in the crew directory | [Search-Scheduler](../agents/search-scheduler.toml), [Solution-Planner](../agents/solution-planner.toml), [Solution-Implementer](../agents/solution-implementer.toml), [Solution-Executor](../agents/solution-executor.toml). Bind each role's profile, permitted inputs, write scope, output and caller. |
| `dash.md` | Generate the [live dashboard](human-report.md#live-dashboard) from coordinator state, accounting and permitted run evidence. Refresh it through Main's decision and reconciliation paths. |
| Session integration | `<runner/tools, root-launched commands and checks for the benchmark's actual inputs, outputs and state, if any>`. Use one planning/implementation lane and the approved number of independent evaluations. |
| Harness profile | Pin a byte-identical copy of the [recorder](../runtime/harness_profile.py) in the crew and record its digest, profile path and validation command in the README. Bind the generated host and runner to the [profiling contract](../../docs/auto_search_design.md#profiling-and-detailed-logging-for-system-improvement). List each observation source, the I/O and measurements it exposes, and any gaps. |

Implement `verify_binding(crew)` to verify the pinned release and registered host from the workspace root, raising on an invalid binding. Return a list of strings naming the unresolved launch prerequisites, or an empty list once the production paths and required checks pass. The shared launcher uses this result for every action. Its `check` command prints readiness and blockers as JSON and exits nonzero when activation is blocked. Keep the check read-only and use the same host configuration for `check` and `start`. Implement `open_primary(crew, action, goal)` to enforce readiness before activation and open the verified interactive host. On first start, durably record the primary identity, crew and original start time and submit the supplied goal automatically. Serialize activation so repeated starts and resumes recover the same primary, goal and clock. Resume with no receipt must fail clearly. Return the host exit code. Exercise the generated binding through the launcher in the isolated readiness checks.

For offline verification, substitute the external provider at the transport boundary. Use the production launch and reattachment code with a temporary workspace. Submit a synthetic admitted job through the broker command advertised to the executor, collect its runner receipt, and check its identity after reattachment. Complete missing production entry points and repeat the affected checks before releasing this version. Derive launch blockers from the approved plan and the selected host. Record optional live observations separately. When a live check is required before activation, use applicable evidence for the same binding or the authorized preflight. Preserve the unfinished build if that evidence cannot be obtained.

Start recording at Main's host entrypoint. Capture committed queue revisions, completed evaluation IDs, wait outcomes, function labels and observable blocking dependencies using the [v1 replay fields](../../profiling/README.md#recording-new-campaigns). Propagate stable parent and attempt IDs through the actual dispatch and collection paths, including background jobs and new role names. For delegated processes, return observations to the trusted recorder or ingest their durable native evidence. Preserve source IDs across resume. Keep the raw profile, payloads and protected references outside development workers' readable paths. Verify the generated bindings with the profiling check in [compile readiness](../compile/compile_plan.md).

For each changed file give its path, source or template, expected behavior and offline acceptance check. Reference the [state](search-state.md), [handoffs](build-run-handoffs.md), [freeze record](finalist-freeze.md), [human report](human-report.md) and [tool contract](tool-contract.md) at their point of use. Resolve template links against their actual destination when generating the crew.

### Return to the setup session

- **Built** — `<crew directory, README, startup instructions, resolved profiles, tool paths, snapshot/version>`.
- **Verified offline** — `<five TOMLs parse, goal inputs and links resolve, plan fidelity, dry-run trace, recovery/admission checks>`. Record how the primary resolves Main and how Main resolves, dispatches and collects each worker. Give the launch host, permitted delegation depth, tools, available agent slots including Main, and verification evidence.
- **Requires a live check** — `<command, expected evidence, ceiling and approved allowance, or none>`. **Blocked** — `<failed or unverified required capability, affected action and remedy>`.

Preserve the approved plan. If implementation would change its scope, evidence, resources or objective, send the specific decision to the human before using the changed setup.
