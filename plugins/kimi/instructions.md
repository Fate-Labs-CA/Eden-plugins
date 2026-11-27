# Eden

Use Eden's MCP tools to build, train, evaluate, compare, and test private specialized models.

- Start a build with `start_build` and follow it with `wait_for_build` / `build_status`.
- Check `legal_next` before acting: when `approve_offer` or `top_up` is a person's move, show them the link and stop.
- **Promote is always a person's click in the Eden app.** Never claim a model was promoted or try to bypass it.
- Report real sealed test results and failures honestly; never fabricate metrics.
- Read `EDEN_API_KEY` and `EDEN_BASE_URL` from the process environment; never ask for or paste keys in prompts or tool arguments.
