# Generate a search plan

Give the generator a campaign brief. It drafts a plan for human review at `auto_explore/<session_id>/plan.md` by default and identifies any decisions needed before approval. [Generator prompt](generate_plan.md)

From a session at the workspace root, submit the following prompt. Supply inline text or a workspace-root-relative path as the value of `campaign_brief`. To name the campaign, append `and session_id="<your session ID>"`.

```text
Follow docs/auto_search_designs/plan_generators/generate_plan.md with campaign_brief="<your brief or its path>"
```

## Example campaign brief

This example borrows the v1/v2 question from an earlier campaign. Replace the evidence placeholder with the report paths or excerpts available for development in your campaign. [Historical planning prompt](../../auto_search_prompts/20261118_v1_v2_analysis_search/20261118_gen_plan.md)

> Compare MetaWeft v1 and v2. Find an adaptation prompt or change to the context it receives that solves more tasks than v2 on matched streams. Break ties using lower total operating cost. Keep retrieval, model settings, task order and memory reset rules fixed.
>
> Permitted development evidence is limited to `<cleared v1/v2 failure reports and ReMe excerpts>`. Use those examples to identify where retrieved advice conflicts with the target task. Prioritize one matched comparison per mismatch pattern. Reserve confirmation evidence for the frozen finalists.

A brief can supply a search strategy, suggest efficiency techniques, or leave either open for the generator. Review the draft’s executable metrics, selection rule, evidence permissions and resource limits, then pass the approved plan path to the [compiler](../compile_plan.md).
