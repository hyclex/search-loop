# Generate a search plan

Give the generator a campaign brief with the objective, benchmark protocol or reference, permitted evidence and resource limits. It drafts a plan for human review at `campaigns/<session_id>/plan.md` by default and identifies any decisions needed before approval. [Generator prompt](generate_plan.md)

From a session at the workspace root, submit the following prompt. Supply inline text or a workspace-root-relative path as the value of `campaign_brief`. To name the campaign, append `and session_id="<your session ID>"`. To draft directly under a custom experiment root, supply `output_path="<EXP_ROOT>/<session_id>/plan.md"`. A draft stored elsewhere will be pinned under the experiment root selected at compilation.

```text
Follow refs/plan_generators/generate_plan.md with campaign_brief="<your brief or its path>".
```

## Example campaign brief

This example uses a benchmark with independent inputs. Supply the baseline and development evidence available for your campaign.

> Improve `<baseline parser>` on the approved set of independent input files. Rank candidates by the number of correct outputs, breaking ties by median runtime under matched conditions. Keep the input format, scorer and hardware fixed.
>
> Use `<development cases and failure reports>` to choose the first comparison. Include a case the baseline already handles so we can detect regressions. Reserve unseen files for the frozen finalists.

A brief can specify a search strategy and state organization, suggest efficiency techniques, or leave these choices open.

Review the draft’s executable metrics, selection rule, evidence permissions and resource limits, then pass the approved plan path and the system settings path to the compiler. [Plan compiler](../../artifacts/compile/compile_plan.md)
