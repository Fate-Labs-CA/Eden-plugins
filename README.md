# Eden plugins

Let Claude Code, Codex, Kimi Code or any MCP client drive Eden: start a build, follow it, answer its decisions, read its traces, compare checkpoints and test a model.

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
claude plugin marketplace add Fate-Labs-CA/Eden-plugins
claude plugin install eden@eden-plugins
claude mcp list       # shows plugin:eden:eden as Connected
```

This adds the tools and the skill. Then ask for a model in your own words.

## Codex

```sh
codex plugin marketplace add Fate-Labs-CA/Eden-plugins
codex plugin add eden@eden-plugins
```

Codex passes `EDEN_API_KEY` and `EDEN_BASE_URL` through from the environment it starts in.

## Kimi Code

In Kimi Code's interactive screen:

```text
/plugins install https://github.com/Fate-Labs-CA/Eden-plugins
/plugins info eden
/reload
```

While this repo is private, clone it and install the folder instead: `/plugins install /path/to/Eden-plugins/plugins/eden`. Kimi starts the server with its own environment, so `EDEN_API_KEY` and `EDEN_BASE_URL` come from the shell that starts Kimi. Don't use `kimi -p '/plugins ...'`: `-p` sends a prompt to the model, it doesn't run the command.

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

To bring a repo and its production traces to Eden, the agent uses [`plugins/eden/skills/eden-export/SKILL.md`](plugins/eden/skills/eden-export/SKILL.md). It runs `eden export` in the customer's repo, which replaces every frontier reply with `REDACTED` before anything leaves the machine, and sends the bundle only after a person says yes.

## Grok, OpenCode, Pi and other clients

Same server file for all of them. Use the full path, and keep the key in the environment you start the client from.

**Grok (Grok Build).** From the xAI docs:

```sh
grok mcp add eden -e EDEN_BASE_URL=http://127.0.0.1:8787 -- python3 /path/to/Eden-plugins/plugins/eden/server/eden_mcp.py
grok mcp doctor
```

Or by hand in `~/.grok/config.toml` (`.grok/config.toml` in a repo with `--scope project`):

```toml
[mcp_servers.eden]
command = "python3"
args = ["/path/to/Eden-plugins/plugins/eden/server/eden_mcp.py"]
env = { EDEN_BASE_URL = "http://127.0.0.1:8787" }
```

Grok passes `EDEN_API_KEY` through from the shell it starts in. Not run here: the `env` and key pass-through are from the docs, so check them with `grok mcp doctor`.

**Kimi Code, by MCP config.** Besides the plugin above, `kimi mcp add --transport stdio eden -- python3 /path/to/Eden-plugins/plugins/eden/server/eden_mcp.py` writes `~/.kimi/mcp.json`, which has the standard `mcpServers` block shown under "Any other MCP client".

**OpenCode.** In `opencode.json` (the OpenCode docs give a local server as a `command` array and `environment`):

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "eden": {
        "type": "local",
        "command": ["python3", "/path/to/Eden-plugins/plugins/eden/server/eden_mcp.py"],
        "environment": { "EDEN_API_KEY": "{env:EDEN_API_KEY}", "EDEN_BASE_URL": "http://127.0.0.1:8787" }
      }
    }
  }
}
```

OpenCode's older releases put the servers straight under `mcp` (no `servers` level). If yours does, drop that level. Not confirmed on a running OpenCode.

**Pi.** Pi has no MCP of its own that we could confirm: the community `pi-mcp-adapter` package reads the standard `mcpServers` block from `~/.pi/agent/mcp.json` (global) or `.pi/mcp.json` (project). Install it with `pi install npm:pi-mcp-adapter`, restart Pi, and use the block under "Any other MCP client". Not confirmed: it comes from that package's README, not from Pi's own docs.

**Cursor.** The same `mcpServers` block, in `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (everywhere).

Setting `EDEN_WEBHOOK_URL` (https, or http on this machine) pings once each time a build needs a person, finishes or stops. `EDEN_APP_URL` is where a person's links point (default `EDEN_BASE_URL`).

## Tools

| Do | Tools |
|---|---|
| Build | `start_build`, `check_build`, `build_status`, `list_builds`, `wait_for_build`, `answer_decision`, `resume_build`, `cancel_build` |
| See what happened | `get_proof`, `list_runs`, `list_steps`, `list_tasks`, `read_trace` |
| Checkpoints | `list_checkpoints`, `compare_checkpoints` |
| Library | `list_models`, `list_recipes` |
| Test | `load_model`, `test_model` |
| Package | `package_info`, `download_package` |
| After promote | `request_pr`, `integration_prompts` |

`build_status` gives the build's state (`working`, `needs_person`, `stopped`, `done`) and `legal_next`: every move and who may make it. A person's move carries an `approval_link`. `request_pr` never opens a pull request: before promotion it says so, and after it you get the person's link and the change to make.

A refusal comes back as `isError`, with a stable `error` code and a plain `message`.

## Tests

```sh
python3 -m unittest discover -s tests
```

`tests/test_server.py` runs the real server process against a stand-in for Eden's API. `tests/test_install.py` runs the install steps above from a local clone in throwaway config folders, and has Claude Code, Codex and Kimi Code report their own connection to the server. Kimi's install runs through its own local server, the one behind its web UI, which is what `/plugins install` calls. The main Eden repo runs this same server against the real factory.
