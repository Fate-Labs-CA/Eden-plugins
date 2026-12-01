# Eden plugins

Let Estelle, Claude Code, Codex, Kimi Code, Grok Build, DeepSeek Harness (`dsh`), Cursor, OpenCode, Pi, Qwen Code, Gemini CLI, Google Antigravity (IDE and `agy` CLI), Hermes Agent, mini-swe-agent, OpenClaw, fx (Vercel), or any MCP client drive Eden: start a build, follow it, answer its decisions, read its traces, compare checkpoints and test a model.

This repo is private and holds client code only. It talks to Eden over Eden's API. There's one server file, Python 3.9 or newer, with nothing to install.

**Promote is a person's click in the Eden app by default (`agent_can_promote: false`).** An owner or admin can enable `agent_can_promote` per project in Project settings (`POST /api/projects/{project}/agent-policy`) so full-scope API keys and the `promote_model` tool may promote; otherwise Eden refuses with `agent_promote_disabled`. An agent's answers are recorded as an agent's, never as a person's.

## Estelle first

Estelle is the founder's coding platform. It installs into the same 16 hosts as Eden and has no model of its own, so Eden works beside it in each one: install Estelle for your host from [Estelle's install pages](https://github.com/Fate-Labs-CA/estelle-plugins/tree/main/docs/install), then add Eden from the section for that host below. Hosts, in order:

| Host | Estelle | Eden |
|---|---|---|
| Claude Code | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/claude.md) | [below](#claude-code) |
| Codex | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/codex.md) | [below](#codex) |
| Kimi Code | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/kimi.md) | [below](#kimi-code) |
| Grok Build | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/grok.md) | [below](#grok-build) |
| DeepSeek Harness (`dsh`) | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/dsh.md) | [below](#deepseek-harness-dsh) |
| Cursor | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/cursor.md) | [below](#cursor) |
| OpenCode | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/opencode.md) | [below](#opencode) |
| Pi | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/pi.md) | [below](#pi) |
| Qwen Code | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/qwen.md) | [below](#qwen-code) |
| Gemini CLI | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/gemini.md) | [below](#gemini-cli) |
| Google Antigravity (IDE and `agy` CLI) | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/antigravity.md) | [below](#google-antigravity-ide-and-agy-cli) |
| Hermes Agent | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/hermes.md) | [below](#hermes-agent) |
| mini-swe-agent (MCP tools through bash) | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/mini-swe-agent.md) | [below](#mini-swe-agent) |
| OpenClaw (native plugin or skills bundle) | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/openclaw-native.md) | [below](#openclaw) |
| fx (Vercel — skills and MCP) | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/fx.md) | [below](#fx-vercel) |

To run the open model Eden trained for you inside any of these, see [Use your Eden model in your coding agent](docs/use-your-eden-model.md). It has a config snippet for each harness that can take a custom model.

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

## Grok Build

Eden ships a Grok plugin: `plugins/eden/.grok-plugin/plugin.json` (skill plus MCP server) and a marketplace file at `.grok-plugin/marketplace.json`. Run on Grok 1.0.89: `grok plugin validate`, install and enable pass, and `grok mcp doctor` shows the server handshake.

```sh
grok plugin install Fate-Labs-CA/Eden-plugins --trust
grok plugin enable eden
grok mcp doctor eden
```

While this repo is private, clone it and use `grok plugin marketplace add /path/to/Eden-plugins`, then `grok plugin install eden --trust`. Grok expands `${EDEN_API_KEY}` and `${EDEN_BASE_URL}` from the shell it starts in.

Without the plugin, add the server by hand. xAI's docs show this, and `grok mcp add` writes the same thing:

```sh
grok mcp add eden -e EDEN_BASE_URL=http://127.0.0.1:8787 -e 'EDEN_API_KEY=${EDEN_API_KEY}' -- python3 /path/to/Eden-plugins/plugins/eden/server/eden_mcp.py
```

```toml
[mcp_servers.eden]
command = "python3"
args = ["/path/to/Eden-plugins/plugins/eden/server/eden_mcp.py"]
env = { EDEN_BASE_URL = "http://127.0.0.1:8787", EDEN_API_KEY = "${EDEN_API_KEY}" }
```

## Pi

Pi 1.5 and later (`@earendil-works/pi-coding-agent`) has MCP built in. Eden ships a Pi package at `plugins/eden` (`package.json` with a `pi` key, one extension that registers the server, and the skill):

```sh
pi install git:github.com/Fate-Labs-CA/Eden-plugins
```

While this repo is private, clone it and run `pi install /path/to/Eden-plugins/plugins/eden`. Run on Pi 1.5.2: `pi -e plugins/eden/pi/eden-extension.mjs --mode rpc` reports `eden: connected, 23 tools`. Pi starts the server with its own environment, so `EDEN_API_KEY` and `EDEN_BASE_URL` come from the shell that starts Pi. Run `/mcp` to check.

Without the package: `pi mcp add eden --env EDEN_BASE_URL=http://127.0.0.1:8787 --env 'EDEN_API_KEY=${EDEN_API_KEY}' -- python3 /path/to/Eden-plugins/plugins/eden/server/eden_mcp.py`, then `pi mcp list`. That writes `~/.pi/agent/mcp.json`, which has the standard `mcpServers` block.

## Kimi Code, by MCP config

Besides the plugin above, `kimi mcp add --transport stdio eden -- python3 /path/to/Eden-plugins/plugins/eden/server/eden_mcp.py` writes `~/.kimi/mcp.json`, which has the standard `mcpServers` block shown under "Any other MCP client". Kimi's docs name `~/.kimi-code/mcp.json` and `.kimi-code/mcp.json` for the same block, so use whichever your version reads.

## OpenCode

In `opencode.json`, the released OpenCode (1.19.6 types: `McpLocalConfig`) takes each server by name straight under `mcp`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "eden": {
      "type": "local",
      "command": ["python3", "/path/to/Eden-plugins/plugins/eden/server/eden_mcp.py"],
      "environment": { "EDEN_API_KEY": "{env:EDEN_API_KEY}", "EDEN_BASE_URL": "http://127.0.0.1:8787" }
    }
  }
}
```

OpenCode's docs site now shows the servers one level lower, under `mcp.servers`, which is the next config version. If your OpenCode is newer than 1.19 and ignores the server, add that level. Not run on OpenCode: it isn't installed here.

## Cursor

Marketplace at `.cursor-plugin/marketplace.json` and plugin at `plugins/cursor/` (skill + `mcp.json`), or add the `mcpServers` block directly in `.cursor/mcp.json` or `~/.cursor/mcp.json`.

## Google Antigravity (IDE and `agy` CLI)

Package: `plugins/antigravity` (`plugin.json`, `mcp_config.json`, `rules/AGENTS.md`, `skills/eden/SKILL.md`, and bundled `server/eden_mcp.py`). Validated with `agy plugin validate --strict`:

```sh
agy plugin install ./Eden-plugins/plugins/antigravity
agy plugin validate --strict ./Eden-plugins/plugins/antigravity
```

Export `EDEN_API_KEY` and `EDEN_BASE_URL` in your shell before starting `agy` or the Antigravity IDE.

## Gemini CLI

Package: root `gemini-extension.json` (and self-contained `plugins/gemini/`):

```sh
gemini extensions install https://github.com/Fate-Labs-CA/Eden-plugins
# or from a local clone:
gemini extensions install ./Eden-plugins/plugins/gemini
```

## Qwen Code

Package: `plugins/qwen/` (`qwen-extension.json`, `instructions.md`, `skills/eden/SKILL.md`, and `server/eden_mcp.py`).

## DeepSeek Harness (`dsh`)

Package: `plugins/dsh/` (`package.json`, `cordis.patch.yml` disabling harness telemetry, `eden-dsh-plugin.mjs`, and `server/eden_mcp.py`):

```sh
dsh plugin --profile web add "file:$PWD/Eden-plugins/plugins/dsh"
```

## Hermes Agent

Package: `plugins/hermes/` (`plugin.yaml`, `__init__.py`, `skills/eden/SKILL.md`, and `server/eden_mcp.py`).

## mini-swe-agent

Package: `plugins/mini-swe-agent/` (`eden.yaml` + zero-dependency bash MCP bridge `eden_cli.py`):

```sh
export EDEN_PLUGIN_ROOT="$PWD/Eden-plugins/plugins/mini-swe-agent"
python3 "$EDEN_PLUGIN_ROOT/eden_cli.py" tools
mini -c mini.yaml -c "$EDEN_PLUGIN_ROOT/eden.yaml" -t "your task"
```

## OpenClaw

- **Native plugin**: `plugins/openclaw-native/` (`openclaw.plugin.json`, `package.json`, `eden-openclaw.mjs`, `skills/`).
- **Skills bundle**: `plugins/openclaw/` (`plugin.json`, `instructions.md`, `skills/`).

## fx (Vercel)

Package: `plugins/fx/` (`mcp.json`, `instructions.md`, `skills/eden/SKILL.md`, and `server/eden_mcp.py`).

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
| Agent fleet | `get_agent_fleet`, `scale_agents_quote`, `scale_agents_apply` |
| After promote | `request_pr`, `integration_prompts` |

`build_status` gives the build's state (`working`, `needs_person`, `stopped`, `done`) and `legal_next`: every move and who may make it. A person's move carries an `approval_link`. `request_pr` never opens a pull request: before promotion it says so, and after it you get the person's link and the change to make.

`legal_next` also reads Eden's money answers from the build. When `agent_may_approve` is false, approving the offer is a person's move (with `approval_link`, `agent_cap_usd` and Eden's reason from `agent_approval_why`). When it is true, the agent may approve and is not told to ask first. When `insufficient_credit` is present, there is a person move `top_up` with `top_up_url`, `add_at_least_usd` and `waits`: the run does not start until it is paid, and it stays waiting at the offer.

A refusal comes back as `isError`, with a stable `error` code and a plain `message`. Every other field Eden sent comes back too, and `status` is the HTTP status. A short balance (402) keeps `add_at_least_usd`, `top_up_url`, `balance_usd`, `needed_usd`, `waits` and `next`. An approval over the agent cap (403) keeps `approval_link`, `cap_usd` and `offer_usd`.

`scale_agents_quote` changes nothing and charges nothing; `scale_agents_apply` takes the quote it returned. Over the cap, or short of credit, they refuse with the fields above.

## Tests

```sh
python3 -m unittest discover -s tests
```

`tests/test_server.py` runs the real server process against a stand-in for Eden's API. `tests/test_install.py` runs the install steps above from a local clone in throwaway config folders, and has Claude Code, Codex and Kimi Code report their own connection to the server. Kimi's install runs through its own local server, the one behind its web UI, which is what `/plugins install` calls. The main Eden repo runs this same server against the real factory.
