# Run the approved search

<!-- Compile-Implementer: bind each placeholder, add any campaign-specific input references Main needs, and remove this comment. The generated file is the goal text submitted automatically by the versioned Python launcher. -->

Create or resume the goal of completing session `<session_id>` under approved plan revision `<plan_revision>`, including its planned confirmation, stopping decision and report.

From the workspace root, launch the named `Main` agent bound to `<crew_dir>/Main.toml`. Give it the full handoff below. On restart, reconnect to the active Main or return its recorded closing report if the campaign is complete. Start a replacement only after reconciling the previous coordinator's status.

- **Approved plan and limits** — `<pinned_plan_path>`, revision `<plan_revision>`.
- **Crew, runner, tool bindings and preflight evidence** — crew version `<crew_version>`, `<crew_dir>/README.md`.
- **Session state and decisions** — `auto_explore/<session_id>/state.json` and `auto_explore/<session_id>/decisions.md`. Main initializes these on first launch.
- **Evidence and outputs** — `raw_logs/auto_explore/<session_id>/` and `auto_explore/<session_id>/`. Use the role-specific evidence references in the crew README.

Keep the goal active while Main monitors the campaign and dispatches the Scheduler's research decisions. Relay the Scheduler's steering briefs and Main's operational facts to the human. Send answers back to Main for recording and dispatch. Close the goal when Main returns the recorded stopping reason and final report with the Scheduler's research findings, and give the human the result and report link.
