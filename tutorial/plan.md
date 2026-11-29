# Search for a better weighted Max-Cut solver

Improve the greedy cut weight by a target mean of 5% on held-out topologies. The candidate is a reusable Python solver and its JSON configuration. Start from greedy, evaluate each proposed change, and use measured results to decide what to try next. Target 15 minutes from launcher start through reporting.

## Campaign inputs and selection

Use the campaign directory name as the session ID. Resolve the problem files below from the tutorial workspace. Pin recoverable copies of the approved plan, benchmark protocol in `problem/README.md`, data manifest, loader, baseline and descriptor, scorer and evaluator, and record the Python version.

Use the fixed 12 Internet Topology Zoo cases and their order in `problem/graphs.toml`. Score all eight development graphs for each variant. Rank eligible batches by descending mean per-graph percentage gain over greedy. A tie keeps the earlier variant. Errors, timeouts and incomplete batches are ineligible. As an offline metric fixture, a triangle with weights 2 (0–1), 3 (1–2) and 4 (0–2) has greedy weight 6; labels [0,0,1] score 7. A candidate missing one graph cannot outrank a complete batch.

The candidate comprises a single-file standard-library Python solver and its JSON configuration. Start each graph in a new process on one CPU, with a one-second wall limit including startup. Pass only the graph, case seed and configuration. The trusted runner owns scoring and restricts filesystem, subprocess and network access. Keep the full cache and raw records outside development worker views. Return permitted per-case results and timings to the Scheduler. Time and resource costs are diagnostic.

## Research decisions

Include the relevant broker command, accepted payload example and return fields in every assignment packet. Supply the selected parent source, configuration and descriptor to build workers. Exercise these packets with exactly the permissions each role receives. Keep worker responses concise enough for two comparisons before the build cutoff.

Keep a ranked queue and one build lane. Evaluate greedy, then test the hypothesis that improving individual vertex flips recover crossing weight missed by greedy placement. The Scheduler chooses the implementation and its settings. After the first challenger returns, dispatch the Scheduler with the per-case scores and runtimes. Have it author and rank at least one new child idea grounded in that result. It may change code, parameters, or both, including replacing the heuristic. For example, variable gains across graphs and ample time could justify multiple starts. Record the parent run ID, observation, proposed change, comparison and priority. Main commits each decision, dispatches the build and evaluation, and returns new evidence to the Scheduler. Aim to evaluate the measured-result child before considering further work.

## Freeze and closeout

Use the first ten minutes for repeated development comparisons. After the first measured child, ask the Scheduler for another evidence-based code or parameter change while a complete comparison still fits. Crossing 5% on development is a reason to keep that parent in the shortlist. The target is measured on held-out graphs. At the development cutoff, or earlier if a genuine blocker exhausts feasible work, record why exploration stopped. Spend the remaining time on the freeze, confirmation and report.

At minute 10 stop admitting builds. Stop outstanding exploration in time to confirm and report by minute 15. Minute 20 is a hard outer deadline, including on resume. Use the existing coding-agent host and its account allowance; benchmark work uses local CPU only. Admit at most one evaluation batch at a time. Retry an infrastructure failure once if the reserve permits. Never retry for a better score.

Freeze the highest-ranked eligible development variant (including greedy), greedy comparator, exact source and config hashes, scorer and ordered protocol before opening confirmation. The trusted runner evaluates the frozen selection and greedy on the four reserved graphs under the matched protocol. Give the Scheduler only released paired results in a separate closeout assignment. Report the adaptive decision, development and confirmation gains, coverage, actual duration, cost coverage and whether the targets were met.

## Campaign and replay records

Main writes the following records under the settings' EXP_ROOT and RAW_ROOT. Include these deliverables in the compiler handoff.

| Directory | Records |
| --- | --- |
| EXP_ROOT/session_id/ | Approved plan and settings, state.json, decisions.md, dash.md, measurements.md, confirmation_freeze.json, summary.md. Link parent attempts and admitted children by ID. Capture current phase, coverage and next action in the dashboard. |
| Session subdirectories | Versioned crew and README in agents/v_01/, exact startup prompt and five runtime role files in prompts/v_01/, session tools in runner/, candidate source, config and adjacent descriptor in variants/variant_id/. |
| RAW_ROOT/session_id/runs/attempt_id/ | Create run_manifest.json on admission with run_id, variant_id, parent and retry lineage, split and status. Preserve resolved_settings.json, variant.json, console.log, source/ and inputs/ with ordered graph identities, seeds, original GraphML or immutable recoverable copies, and the pinned graphs.toml. Retain each attempt, including failures. Store the authoritative evaluator JSON as result.json when available. |
| RAW_ROOT/session_id/search/ | Assignment and launch receipts, readiness checks, versioned reports, report-release.json and the viewer's profile.sqlite3. Keep raw attempts, traces and protected inputs in the trusted runner's custody. |

Use the same attempt IDs as keys in state.json's jobs map and as raw attempt directory names. Preserve source and resolved parameters before execution. Write status `completed` only for an eligible full batch. Record partial coverage, failures and unknown charges explicitly. Main serializes state and manifest updates and reconciles them on resume.

Write confirmation_freeze.json before confirmation, pinning the finalist, comparator, source/config hashes, protocol and admitted confirmation run_ids. After terminal confirmation, write search/report-release.json with the freeze_sha256 and the released run_ids. Any retry gets its own ID and preserves the original frozen choice. Reserve retry IDs in the freeze. Restrict all access to raw confirmation manifests and outcomes through the host until release.

Render measurements.md from the authoritative case records with the supplied measurements renderer at `problem/measurements.py` under the coordinator lock, passing the session directory and its matching raw directory. Publish its output atomically after admission, reconciliation and reporting release. Link the published table from the dashboard and closing report. Before release show confirmation as sealed; after release show matched coverage and mean paired gain. During offline readiness, exercise these paths with synthetic attempts, including a retry, and verify the profile viewer discovers the session.
