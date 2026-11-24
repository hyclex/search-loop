# Run the approved search

<!-- Compile-Implementer: bind each placeholder, add any campaign-specific input references Main needs, and remove this comment. The generated file is the complete goal prompt. -->

Create or resume the goal of completing session `<session_id>` under approved plan revision `<plan_revision>`, including its planned confirmation, stopping decision and report.

From the workspace root, launch the named `Main` agent bound to `auto_explore/<session_id>/agents/<crew_version>/Main.toml`. Give it the full handoff below. On restart, reconnect to the active Main or return its recorded closing report if the campaign is complete. Start a replacement only after reconciling the previous coordinator's status.

- **Approved plan and limits** — `<pinned_plan_path>`, revision `<plan_revision>`.
- **Crew, runner, tool bindings and preflight evidence** — `auto_explore/<session_id>/agents/<crew_version>/README.md`.
- **Session state and decisions** — `auto_explore/<session_id>/state.json` and `auto_explore/<session_id>/decisions.md`. Main initializes these on first launch.
- **Evidence and outputs** — `raw_logs/auto_explore/<session_id>/` and `auto_explore/<session_id>/`. Use the role-specific evidence references in the crew README.

Keep the goal active while Main coordinates the campaign. Relay Main's decision briefs to the human and send the answers back to the same coordinator. Close the goal when Main returns the recorded stopping decision and final report, and give the human the result and report link.
