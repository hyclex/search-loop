# Search state

**Summary** — For session `<session_id>`, record what Main can admit next, what is already committed, and which evidence supports the next decision. Main alone updates `auto_explore/<session_id>/state.json`. Workers return deltas by ID. [Session paths and ownership](../auto_search_design.md#detailed-paths)

Use the following logical fields in the compiled state. A queue entry points to one idea or work record. Rebuilding a sorted view must preserve the underlying IDs and lineage.

| Field | Record |
| --- | --- |
| Session | Session ID, state revision, approved plan revision, crew version, phase, last update, stopping reason or pending human decision. |
| Ideas and queue | Stable idea ID, parent idea/variant IDs (zero or more), hypothesis, intended change, supporting development evidence refs, eligibility/control, disposition. Ordered IDs carry rank, reason and proposed next stage under the plan's search policy. |
| Variants | Variant ID, idea ID, parent variant IDs, descriptor and recoverable source references, build status, verification evidence. |
| Runs and attempts | Unique run ID and variant ID, protocol/stage, independent stream or repetition identities, launch status, linked evidence and coverage. Link recovery to parent/origin run IDs and committed boundary. Preserve every attempt and its own costs. |
| Resources | Plan caps and units, time remaining, current workers and physical requests, committed work, incurred costs and unknown usage, protected confirmation/reporting allowance. Reconcile closed reservations against the attempt evidence. |
| Evidence and decisions | Links to permitted source artifacts, decision record, frozen finalist record and report versions. Index protected evidence by opaque reference with access scope. |

Example scheduler return for one ranked idea. The compiler may bind these fields to the session's existing state format.

```json
{
  "input_state_revision": "<revision>",
  "idea_id": "<idea>",
  "parents": ["<parent variant or idea>"],
  "hypothesis": "<mechanism and intended change>",
  "evidence_refs": ["<permitted development observation>"],
  "rank": 1,
  "next_stage": "<approved stage>",
  "reason": "<why this comparison is worth its estimated cost>"
}
```

### Worker return

```text
Session / input state revision / plan revision / crew version:
Worker / assignment ID / idea, variant or run IDs:
Observed status and evidence references:
Proposed queue, disposition or resource change and reason:
Outstanding commitment, uncertainty or decision:
```

Main checks the assignment is current and applies the return once. A stale queue suggestion cannot cancel work already admitted. Reconcile an ambiguous launch against its durable run identity before retrying. Publish shared indexes under the coordinator's serialized update procedure.

Keep the run's native status, reason and actual coverage. A completed stream may contain unsolved tasks. A partial/pruned stream, exhausted infrastructure attempt or failed build carries its own disposition. Derive performance and cost views from preserved evidence. Keep an unknown charge explicit. [Build and run handoffs](build-run-handoffs.md) · [Human report](human-report.md)
