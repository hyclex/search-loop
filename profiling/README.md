# Search Loop profile viewer

Open a campaign to see which agents used the weekly Codex allowance, which work held up completion, and what each concurrent operation was doing at a particular point in time. The viewer reads version 1 Search Loop profiles. Python 3.11+ and a browser are sufficient.

## Quick start

Run the viewer and test commands from `tool/search_loop/`.

```sh
python3 -B profiling/serve.py --demo
```

Open **http://127.0.0.1:8766**. Select **Parallel search · offline demo**. The demo creates a temporary campaign with parallel six- and ten-second requests. Inspect **Profiling**, then open **Replay** and jump to the first evaluation finish. The other request is still running. Press Ctrl+C to stop the server.

For your own campaigns, run the server on the machine holding the logs. Supply the directory immediately above the campaign directories. For a locally run tutorial:

```sh
python3 -B profiling/serve.py --raw-root tutorial/raw_logs/auto_explore
```

Choose **Search** or **Compilation v_XX** using the phase selector. The catalog defaults to Search when available, otherwise to the newest recorded crew version. Times and quota figures refer to the selected phase. Compiler replay offers assignment, turn and handoff jumps. Compiler response records carry token usage and receipt time. Request latency requires separately observed request boundaries. Partial coverage is indicated in Profiling. [Automatic compiler capture and historical import](../artifacts/compile/PROFILE.md)

A compiler dispatch that failed or was cancelled before it acquired a child thread contributes no compiler usage. Once a thread is registered, missing turn or response evidence leaves the compilation’s weekly estimate unavailable.

The discovery patterns are `<raw-root>/*/search/profile.sqlite3` and `<raw-root>/*/compile/v_*/profile.sqlite3`. An empty list means the chosen root has no discoverable campaigns. The viewer skips pre-standard collections. A campaign with an unfinished Main appears through its latest observation. **Refresh** opens a new snapshot.

### From another machine

1. Start the same `--raw-root` command on the server and leave it running.
2. On your laptop, forward the port through your SSH server alias or account.

   ```sh
   ssh -N -o ExitOnForwardFailure=yes -L 8766:127.0.0.1:8766 user@server
   ```

3. Open **http://127.0.0.1:8766** on the laptop. If that laptop port is busy, use `-L 8767:127.0.0.1:8766` and open port 8767. To change the server port, pass `--port` to the viewer and update the tunnel destination.

The server binds to loopback and is intended for an authorized reader on a trusted host. Logs can contain full agent messages and tool responses. The browser loads selected operation payloads on demand. Keep the server and any tunnel in terminals accessible to the log owner.

## Reading the statistics

**Weekly pp** means percentage points of the weekly allowance. For example, a drop from 26% remaining to 22% is four points. **Share** is the role’s fraction of allocated spend in the selected window. If weekly estimates are unavailable, recorded search credits supply the share and ranking where available. The top three ranked search roles get function breakdowns for that window.

| Measurement | How to interpret it |
| --- | --- |
| Weekly estimate | Allocate net account movement using comparable attributable credits when complete. Otherwise weight uncached input, cached input, and output using the campaign’s recorded model weights. If weights or cache counts are incomplete, use input plus output uniformly across roles. The displayed basis identifies the method. Missing token totals can leave a quota interval unallocated. |
| Quota observations | Account readings are rounded and may include work by other sessions. Each comparable reset interval contributes its net endpoint change. Fluctuations within an identified reset period are counted once. An increase with unknown reset identity makes that interval unusable. Replay shows a retrospective allocation of the campaign estimate through the selected step. |
| Requests, responses and turns | A physical `model_call` supplies a request boundary, including failed attempts. With the supported native companion, applied response updates must match per-thread counter deltas and reconcile with the turn’s input, cached and output totals. Other campaigns show available turn-level usage. Physical requests take precedence over their enclosing turn. Response-only evidence supplies no request latency. |
| Per-unit values | The switch divides token totals by units reporting the respective field. A row with mixed request, response and turn units leaves per-unit estimates unavailable. The reporting-coverage section gives denominators. Counts, shares, attributable raw credits, and window time totals retain their units. |
| Aggregate seconds | Sum outer recorded invocations for each actor and owner, including overlaps across parallel work. Enclosing same-actor operations cover their children. The Main envelope and account observations are excluded. An unfinished invocation contributes through the snapshot boundary. |
| Critical-path seconds | Follow explicit blocking dependencies backward from campaign completion. At a join, the predecessor finishing last determines the critical branch. A fully covered path accounts for elapsed time once. Equal finish times select the lexically first operation ID and flag the tie. Missing dependencies or timing gaps leave the column unavailable. |
| Window | Bounds use eighths of elapsed time from Main start to Main finish or latest observation. Receipts belong to the window containing completion, with the end excluded except at T. Durations are clipped at both edges. A call can contribute elapsed time before its usage is reported. |

Candidate-owned work has its own table and is excluded from Codex weekly allocation. Zero represents a known zero or no matching contribution to an available metric. A dash represents unavailable evidence. Function breakdowns prefer recorded function labels, then labeled parents, tool names and stages.

## Inspecting replay

Use **Previous**, **Next**, or the left/right arrow keys. The rail jumps to a tenth of elapsed time, an observed queue change, or an evaluation finish. A time jump selects the first displayed boundary reaching the target. The endpoints select the first and last steps.

Each step shows the selected operation and concurrent work. Expand **Input** or **Output** to inspect captured evidence. Output appears at the finish boundary. Original UTC timestamps and observation sequence numbers remain visible even when sources have different clock precision. Unchanged consecutive polls with the same target are expandable as a group.

The queue pane shows the latest *observed* revision, including immediately selected ideas when recorded. Historical tutorial profiles can supply structured snapshots in successful `view` and decision-`commit` responses. Runner job finishes provide evaluation jumps by run and variant. The final mutable campaign state cannot establish earlier queue contents.

## Recording new campaigns

Continue using the [shared v1 recorder](../artifacts/runtime/harness_profile.py). The following optional `replay` fields live inside the usual start or finish data. They preserve the original operation ID, parent, status, evidence and metrics. The [demo producer](demo.py) exercises the fields.

| Boundary | Field and meaning |
| --- | --- |
| Start, where known | `function` gives the role-specific function label. `wait_target` gives a stable target for a poll. |
| Poll finish | Set `unchanged: true` only for a successful check with unchanged state. Preserve failures and completion transitions. |
| Successful state commit | `queue` carries a full snapshot such as `{"revision":4,"queue":["v2"],"ideas":{"v2":{"hypothesis":"…"}},"lane":null}`. Supply stable ordered IDs, public idea details, and the selected ID when applicable. Record the initial snapshot as well as later revisions. |
| Evaluation finish | `test` identifies the major idea evaluation, including its run ID or attempt. The regular finish status supplies its outcome. Emit this once per major evaluation. |
| Timed work segment start | `predecessors` lists the observed operation IDs whose completion was required before the segment could start. An empty list begins at Main start. Instrument positive-duration work and scheduling gaps as distinct segments at their actual boundaries. At a fork each dependent branch references its required predecessor. At a join record the work that actually gated dispatch. |
| Main finish | `terminal` lists the timed segments required for completion. The latest terminal must meet the root finish. For each reachable segment the latest predecessor must meet its start. Record timing gaps explicitly when observed. |
| Main start, if available | `credit_weights` maps model names to three comparable relative rates for uncached input, cached input, and output tokens. Preserve the rate source with campaign provenance. |
| Weekly quota receipt | `weekly_reset` identifies the quota period, preferably by its reset instant. A supported native quota payload can also provide the reset timestamp. Keep quota measurements account-scoped. |

Capture structured fields at the trusted host’s observation or commit boundary. Restrict idea details and references to evidence permitted for replay. The server opens registered session-relative evidence fields and rejects references escaping the session or entering protected, sealed or Codex-private directories. Ordinary payload text is escaped by the browser. The optional native adapter reads applied `thread/tokenUsage/updated` records in `search/native.sqlite3` for known turns.

## Offline verification

```sh
python3 -B -m unittest discover -s tests -v
```

The viewer tests cover the frozen v1 fixture, discovery, unfinished snapshots, response reconciliation, nested requests and retries, quota periods, time windows, critical-path evidence and paged references. The demo and these tests require no model calls.
