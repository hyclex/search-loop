# Compiler capture

The setup session records both compiler assignments under `<RAW_ROOT>/<session>/compile/<crew_version>/profile.sqlite3`. Each crew gets its own clock, profile and weekly accounting interval. The normal compile request runs this procedure. No additional operator command is needed.

## During compilation

After pinning the approved plan and binding the roles, run the commands below from the configured workspace root. Set `loop`, `crew`, and `pinned_plan` to the actual paths. The collector takes the raw root from the crew’s bound settings. Pass `--session` when the declared session ID differs from the session directory name.

```bash
profile() { python3 -B "$loop/artifacts/compile/compile_profile.py" --crew-dir "$crew" --plan "$pinned_plan" "$@"; }
profile begin --setup-thread "$setup_thread"
profile dispatch planner-1 Compile-Planner --note "Produce the versioned compile plan"
# Spawn the named Planner. Use the exact child ID returned by this dispatch.
profile sync planner-1 --thread "$planner_thread"
# After each follow-up and after the final join, repeat sync.
profile sync planner-1 --thread "$planner_thread"
profile return planner-1 --status succeeded --note "Validated compile-plan.md"
profile dispatch implementer-1 Compile-Implementer --note "Build and verify the crew"
# Capture the returned child identity immediately and sync again at handoff.
profile sync implementer-1 --thread "$implementer_thread"
profile sync implementer-1 --thread "$implementer_thread"
# Record success after the published launcher check passes on the actual crew.
profile return implementer-1 --status succeeded --note "Crew handoff and launcher readiness verified"
profile finish --status succeeded --note "Compilation handoff complete"
```

Use actual outcomes and assignment text. Record a failed or cancelled attempt with its own return, including the launch error or native invocation ID. A replacement gets a new attempt ID and `dispatch ... --retry-of <prior-attempt>`. A follow-up on a dedicated compiler thread uses its existing attempt. Repeat `begin`, `dispatch`, `sync`, or `return` with the same identities and data on resume. Leave open work unfinished while its outcome is unknown. The profile is available to the viewer after `begin`.

A named child must match both the setup thread and compiler role. For a deliberately delegated compiler assignment, pass `--mode delegated` and the exact child ID returned for that assignment. For a separately launched compiler process, pass `--mode standalone` and its recorded invocation thread ID. These options rely on the setup session’s explicit dispatch binding. Preserve the dispatch evidence with the crew. Use dedicated compiler threads. The collector locates the exact rollout filename in the selected Codex home, or accepts `--rollout /path/to/rollout.jsonl`. If the host withholds its rollout, retain dispatch and return with the reason for the gap. Never substitute a nearby session based on filename date, model, or nickname.

## Import a past compilation

Build a JSON manifest from the setup dispatch and return records. Supply the pinned plan digest, exact parent and child identities, timestamps with UTC offsets, and actual status. A relative rollout path is relative to the manifest. Both the session and crew must match the collector destination. For example, one failed attempt followed by a successful retry can be represented as follows (replace the placeholders with source evidence).

```json
{
  "session": "maxcut-demo",
  "crew": "v_01",
  "plan_sha256": "<digest of pinned plan bytes>",
  "setup_thread": "<setup thread ID>",
  "started_at": "2026-11-27T12:00:00Z",
  "assignments": [
    {"attempt":"planner-1","role":"Compile-Planner","dispatched_at":"2026-11-27T12:00:01Z","returned_at":"2026-11-27T12:00:02Z","status":"failed","output":"Routing failed before a child was available"},
    {"attempt":"planner-2","retry_of":"planner-1","role":"Compile-Planner","thread":"<child UUID>","dispatched_at":"2026-11-27T12:00:03Z","returned_at":"2026-11-27T12:03:00Z","status":"succeeded"},
    {"attempt":"implementer-1","role":"Compile-Implementer","thread":"<child UUID>","dispatched_at":"2026-11-27T12:04:00Z","returned_at":"2026-11-27T12:12:00Z","status":"succeeded"}
  ],
  "finished_at": "2026-11-27T12:12:01Z",
  "status": "succeeded"
}
```

```bash
python3 -B "$loop/artifacts/compile/compile_profile.py" --crew-dir "$crew" --plan "$pinned_plan" import compilation.json
```

Omit return or finish fields for genuinely unfinished work. Use `--raw-root <destination>` before `import` to verify an import in a separate archive. Input or output notes, explicit rollout paths, and dispatch modes are optional per assignment. The manifest supplies the historical campaign association. The collector checks the digest, identities, available host lineage, cumulative token counters, and operation intervals before publishing. Conflicting receipts leave the existing profile intact.

The resulting SQLite file contains the selected evidence, including compiler messages and tool arguments/results. Preserve it with the raw campaign and restrict access to authorized log readers. Replaying the archive requires no access to a Codex home. A tool finish indicates that the host returned output. Inspect the output for the underlying command result.
