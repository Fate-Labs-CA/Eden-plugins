# Eden plugins

Let Claude Code, Codex or any MCP client drive Eden: start a build, follow it, answer its decisions, read its traces, compare checkpoints and test a model.

This repo is private and holds client code only. It talks to Eden over Eden's API. There's one server file, Python 3.9 or newer, with nothing to install.

**Promote stays a person's click in the Eden app.** There's no tool for it, and Eden refuses every other way. An agent's answers are recorded as an agent's, never as a person's.

## First, get a key

Open **API keys** in Eden and make one, or run `eden keys create --project PROJECT --name my-agent`. It's shown once. Then put it where your client starts:

```sh
export EDEN_API_KEY=edk_...
export EDEN_BASE_URL=http://127.0.0.1:8787   # the default: Eden on this machine
```

Never put a key in a prompt or a tool argument. The server reads it from its environment, so a model never sees it.

## Claude Code

```sh
claude plugin marketplace add uqeu/Eden-plugins
claude plugin install eden@eden-plugins
claude mcp list       # shows plugin:eden:eden as Connected
```

This adds the tools and the skill. Then ask for a model in your own words.

## Codex

```sh
codex plugin marketplace add uqeu/Eden-plugins
codex plugin add eden@eden-plugins
```

Codex passes `EDEN_API_KEY` and `EDEN_BASE_URL` through from the environment it starts in.

## Any other MCP client

Clone this repo, then point the client at the server. It speaks MCP over stdin and stdout:

```json
{
  "mcpServers": {
    "eden": {
      "command": "python3",
      "args": ["/path/to/Eden-plugins/plugins/eden/server/eden_mcp.py"],
      "env": { "EDEN_API_KEY": "edk_...", "EDEN_BASE_URL": "http://127.0.0.1:8787" }
    }
  }
}
```

To teach the agent the workflow too, give it [`plugins/eden/skills/eden/SKILL.md`](plugins/eden/skills/eden/SKILL.md).

## Tools

| Do | Tools |
|---|---|
| Build | `start_build`, `check_build`, `list_builds`, `wait_for_build`, `answer_decision`, `resume_build`, `cancel_build` |
| See what happened | `list_runs`, `list_steps`, `list_tasks`, `read_trace` |
| Checkpoints | `list_checkpoints`, `compare_checkpoints` |
| Library | `list_models`, `list_recipes` |
| Test | `load_model`, `test_model` |
| Package | `package_info`, `download_package` |

A refusal comes back as `isError`, with a stable `error` code and a plain `message`.

## Tests

```sh
python3 -m unittest discover -s tests
```

`tests/test_server.py` runs the real server process against a stand-in for Eden's API. `tests/test_install.py` runs the install steps above from a local clone in throwaway config folders, and has Claude Code and Codex report their own connection to the server. The main Eden repo runs this same server against the real factory.
