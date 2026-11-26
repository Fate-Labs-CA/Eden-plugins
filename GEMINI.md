# Eden

Eden turns one sentence into a trained, tested open-weight model. This extension gives you Eden's MCP server (server name `eden`, tools such as `start_build`, `build_status`, `wait_for_build`, `answer_decision`, `cancel_build`, `read_trace`, `test_model`). Everything below applies whenever someone asks to build, check or test a model with Eden.

- Start with `start_build`, follow with `wait_for_build`, and read `build_status` and its `legal_next` before you act. `cancel_build` stops a build's running job (there is no `stop_build`); `resume_build` picks it up again.
- Promote is a person's click in the Eden app. You have no tool for it and Eden refuses every other way. Tell the person where to click.
- The key is `EDEN_API_KEY`, set when the extension was installed (`gemini extensions config eden`). Never ask for it in chat, print it, or put it in a tool argument. `no_api_key` means the person has to make one on the API keys page in Eden.
- Your answers in Eden are recorded as an agent's, never as the person's. Ask before you approve anything on their behalf, and approve spending only when `legal_next` says `agent_may_approve`.

@./plugins/eden/skills/eden/SKILL.md
