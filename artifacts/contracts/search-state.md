# Search state

**Summary** — For session `<session_id>`, record the Scheduler's research decisions, the work Main has committed, and the evidence behind each action. Main alone updates `<EXP_ROOT>/<session_id>/state.json`. Workers return changes by ID. [Session paths and ownership](../../docs/auto_search_design.md#detailed-paths)

Use the following logical fields in the compiled state. A queue entry points to one idea or work record. Rebuilding a sorted view must preserve the underlying IDs and lineage.

| Field | Record |
| --- | --- |
| Session | Session ID, state revision, approved plan revision, crew version, phase, last update, stopping reason or pending human decision. |
| Ideas and queue | Stable idea ID, parent idea/variant IDs (zero or more), hypothesis, intended change, supporting development evidence refs, eligibility/control, disposition. Ordered IDs carry the Scheduler's rank, reason and next stage under the plan's search policy. |
| Strategy state, when used | Record the plan's prescribed representation or the Scheduler's reason for choosing one within the plan. For MCTS, give nodes stable IDs, the idea or higher-level decision they represent, parent/child links, and the visit counts and value estimates used for selection. Link each update to its development evidence and corresponding queue or run IDs. |
| Variants | Variant ID, idea ID, parent variant IDs, descriptor and recoverable source references, build status, verification evidence. |
| Runs and attempts | Unique run ID and variant ID, protocol/stage, independent stream or repetition identities, launch status, linked evidence and coverage. Link recovery to parent/origin run IDs and committed boundary. Preserve every attempt and its own costs. |
| Resources | Plan caps and units, time remaining, current workers and physical requests, committed work, incurred costs and unknown usage, protected confirmation/reporting allowance. Reconcile closed reservations against the attempt evidence. |
| Evidence and decisions | Decision author and rationale, links to permitted source artifacts, decision record, frozen finalist record and report versions. Index protected evidence by opaque reference with access scope. |

The ordinary archive and queue suffice when the strategy needs no additional state. The Scheduler preserves any specified search design and may adopt an MCTS representation when it helps allocate evaluations within that design. Keep the ordered queue as Main's dispatch input in either case. Below is a Scheduler return for one ranked idea. The compiler may bind these fields to the session's existing state format.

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

For example, suppose the chosen MCTS rule counts each completed development evaluation as one visit and averages its scores. A branch with two visits totaling 1.2 receives a score of 0.9 from run `r7`. The Scheduler returns the node and ancestor updates with `r7` as their evidence. The branch now has three visits and a mean of 0.7. A retry referencing that same observation leaves those statistics unchanged.

### Worker return

```text
Session / input state revision / plan revision / crew version:
Worker / assignment ID / idea, variant or run IDs:
Observed status and evidence references:
Scheduler decision and any strategy-state update, or other worker's result:
Outstanding commitment, uncertainty or decision:
```

Main checks the revision, plan and available resources, then applies the decision and any strategy-state update once per assignment. A replayed result cannot add a second visit for the same observation. Return stale or infeasible actions to the Scheduler with current facts and preserve existing commitments. Reconcile an ambiguous launch against its durable run identity before retrying. Publish shared indexes under the coordinator's serialized update procedure.

Keep the run's native status, reason and actual coverage. A completed stream may contain unsolved tasks. A partial/pruned stream, exhausted infrastructure attempt or failed build carries its own disposition. Derive performance and cost views from preserved evidence. Keep an unknown charge explicit. [Build and run handoffs](build-run-handoffs.md) · [Human report](human-report.md)
