# Eden

Use Eden's MCP tools to build, train, evaluate, promote (when allowed), manage, and test private specialized models end-to-end.

- You can drive Eden end-to-end within the project's agent spend cap (check limits and permissions with `get_agent_policy`).
- Start a build with `start_build` and follow it with `wait_for_build` / `build_status`. Attach sources at `answer_questions` with `attach_source`, and manage builds with `delete_build`, `archive_build`, `restore_build`, `delete_failed_builds`, `warm_build`, and `send_build_message`.
- Monitor live fleet telemetry and build health with `fleet_status`, `model_telemetry`, and `build_health`.
- Check `legal_next` before acting: when `approve_offer` or `top_up` is a person's move, show them the link and stop. Pass optional `spend_limit_usd` or `feasibility_acknowledged` to `answer_decision` when needed.
- Promote respects the project's server-side `agent_can_promote` toggle: when `legal_next` lists `promote_model` for the agent (`requires_person` is false), you may call `promote_model`; otherwise show the person the approval link and stop. Never claim a model was promoted if refused.
- Report real sealed test results and failures honestly; never fabricate metrics.
- Credentials come from `EDEN_API_KEY` / `EDEN_BASE_URL` in the environment or `~/.eden/config.json` (default `https://eden.fatelabs.ca`); never ask for or paste keys in prompts or tool arguments.
