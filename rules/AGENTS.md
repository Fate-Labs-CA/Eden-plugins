# Eden

Eden turns one sentence into a trained, tested open-weight model. This plugin gives you Eden's MCP tools (`sign_up`, `log_in`, `start_build`, `build_status`, `wait_for_build`, `answer_decision`, `cancel_build`, `read_trace`, `test_model`, and more) and the `eden` skill, which has the full workflow.

- Read `build_status` and its `legal_next` before you act. `cancel_build` stops a build's running job (there is no `stop_build`); `resume_build` picks it up again.
- Promote is a person's click in the Eden app. You have no tool for it and Eden refuses every other way.
- The key is the plugin's `EDEN_API_KEY` variable, or the one `sign_up` or `log_in` stored. Never ask for it in chat, print it, or put it in a tool argument. With none (`no_api_key`), call `sign_up` (or `log_in`): show the person the link and code, tell them to click Allow, then call it again with `wait: true`.
- Your answers in Eden are recorded as an agent's, never as the person's. Ask before you approve anything on their behalf.
