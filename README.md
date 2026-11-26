# Fate Labs Eden plugins

Let Estelle, Claude Code, Codex, Kimi Code, Grok Build, Pi, OpenCode, Cursor, Gemini CLI, Antigravity or any MCP client drive Eden: start a build, follow it, answer its decisions, read its traces, compare checkpoints and test a model.

This repo holds client code only. It talks to Eden over Eden's API, by default the hosted Eden at https://eden.fatelabs.ca. There's one server file, Python 3.9 or newer, with nothing to install.

**Promote stays a person's click in the Eden app.** There's no tool for it, and Eden refuses every other way. An agent's answers are recorded as an agent's, never as a person's.

## Estelle first

Estelle is Fate Labs' coding platform. It installs into the same hosts as Eden and has no model of its own, so Eden works beside it in each one: install Estelle for your host from [Estelle's install pages](https://github.com/Fate-Labs-CA/estelle-plugins/tree/main/docs/install), then add Eden from the section for that host below. Hosts, in order:

| Host | Estelle | Eden |
|---|---|---|
| Claude Code | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/claude.md) | [below](#claude-code) |
| Codex | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/codex.md) | [below](#codex) |
| Kimi Code | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/kimi.md) | [below](#kimi-code) |
| Grok Build | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/grok.md) | [below](#grok-build) |
| Pi | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/pi.md) | [below](#pi) |
| OpenCode | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/opencode.md) | [below](#opencode) |
| Cursor | [install](https://github.com/Fate-Labs-CA/estelle-plugins/blob/main/docs/install/cursor.md) | [below](#cursor) |
| Gemini CLI | not yet | [below](#gemini-cli) |
| Antigravity | not yet | [below](#antigravity) |

To run the open model Eden trained for you inside any of these, see [Use your Eden model in your coding agent](docs/use-your-eden-model.md). It has a config snippet for each harness that can take a custom model.

## First, get a key

Open **API keys** in Eden and make one, or run `eden keys create --project PROJECT --name my-agent`. It's shown once. Then put it where your client starts:

```sh
export EDEN_API_KEY=edk_...
# optional: the default is the hosted Eden, https://eden.fatelabs.ca
# for Eden on this machine: export EDEN_BASE_URL=http://127.0.0.1:8787
```

Never put a key in a prompt or a tool argument. The server reads it from its environment, so a model never sees it.

### Or let your agent sign you up

No key, no copy and paste: ask your agent to call `sign_up` (new to Eden) or `log_in` (you have an account). Two steps, because a tool call shouldn't block for minutes:

1. `sign_up` returns a link and a code. Open the link, check the code matches, and click **Allow** (or **Deny**, and nothing is created).
2. Tell the agent you did. It calls `sign_up` again with `wait: true`, which waits up to 55 seconds for your click (it says so if it is still waiting, and you repeat) and then stores the key.

Arguments, all optional: `client` (which agent this is; detected from the host, or set `EDEN_CLIENT`), `scope` (`full`, the default, `read` or `inference`; ask for the least you need) and `wait`. It uses Eden's device-authorization routes, `/api/agent-signup/start` and `/token` (RFC 8628 style), which need no key. The link is good for 10 minutes.

The key comes back once. It is used at once by the running server, so the next tool works without a restart, and it is saved for next time the way your machine keeps secrets. It is never printed (only its first 12 characters, so you can find it on the API keys page), never a tool argument and never written inside a repo:

| Where you run | Where the key is kept |
|---|---|
| macOS, hosted Eden | the login keychain, service `eden`, account `api_key` (set `EDEN_KEYCHAIN=off` to skip it) |
| Anything else, or Eden on this machine | `~/.config/eden/credentials.json` (mode 0600), the same file the `eden` CLI uses |
| Gemini CLI, Antigravity | the same two places; the server reads them when it starts, so no extension setting is needed. To keep the key in the extension's own settings instead, make one on the API keys page and run `gemini extensions config eden` (Gemini CLI) or fill `EDEN_API_KEY` in the plugin's variables (Antigravity) |

`EDEN_API_KEY`, when set, always wins over a stored key, and a stored key is only used for the Eden address it was made for.

## Claude Code

```sh
claude plugin marketplace add Fate-Labs-CA/Eden-plugins
claude plugin install eden@eden-plugins
claude mcp list       # shows plugin:eden:eden as Connected
```

This adds the tools and the skill. Then ask for a model in your own words.

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you.

## Codex

```sh
codex plugin marketplace add Fate-Labs-CA/Eden-plugins
codex plugin add eden@eden-plugins
```

Codex passes `EDEN_API_KEY` and `EDEN_BASE_URL` through from the environment it starts in.

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you.

## Kimi Code

In Kimi Code's interactive screen:

```text
/plugins install https://github.com/Fate-Labs-CA/Eden-plugins
/plugins info eden
/reload
```

To install from a clone instead: `/plugins install /path/to/Eden-plugins/plugins/eden`. Kimi starts the server with its own environment, so `EDEN_API_KEY` and `EDEN_BASE_URL` come from the shell that starts Kimi. Don't use `kimi -p '/plugins ...'`: `-p` sends a prompt to the model, it doesn't run the command.

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you.

## Any other MCP client

Clone this repo, then point the client at the server. It speaks MCP over stdin and stdout:

```json
{
  "mcpServers": {
    "eden": {
      "command": "python3",
      "args": ["/path/to/Eden-plugins/plugins/eden/server/eden_mcp.py"],
      "env": { "EDEN_API_KEY": "edk_...", "EDEN_BASE_URL": "https://eden.fatelabs.ca" }
    }
  }
}
```

(`EDEN_BASE_URL` is optional: the server defaults to the hosted Eden. Use `http://127.0.0.1:8787` for Eden on this machine.)

To teach the agent the workflow too, give it [`plugins/eden/skills/eden/SKILL.md`](plugins/eden/skills/eden/SKILL.md).

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you.

To bring a repo and its production traces to Eden, the agent uses [`plugins/eden/skills/eden-export/SKILL.md`](plugins/eden/skills/eden-export/SKILL.md). It runs `eden export` in the customer's repo, which replaces every frontier reply with `REDACTED` before anything leaves the machine, and sends the bundle only after a person says yes.

## Grok Build

Eden ships a Grok plugin: `plugins/eden/.grok-plugin/plugin.json` (skill plus MCP server) and a marketplace file at `.grok-plugin/marketplace.json`. Run on Grok 1.0.89: `grok plugin validate`, install and enable pass, and `grok mcp doctor` shows the server handshake.

```sh
grok plugin install Fate-Labs-CA/Eden-plugins --trust
grok plugin enable eden
grok mcp doctor eden
```

To use a clone instead, run `grok plugin marketplace add /path/to/Eden-plugins`, then `grok plugin install eden --trust`. Grok expands `${EDEN_API_KEY}` and `${EDEN_BASE_URL}` from the shell it starts in.

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you.

Without the plugin, add the server by hand. xAI's docs show this, and `grok mcp add` writes the same thing:

```sh
grok mcp add eden -e EDEN_BASE_URL=https://eden.fatelabs.ca -e 'EDEN_API_KEY=${EDEN_API_KEY}' -- python3 /path/to/Eden-plugins/plugins/eden/server/eden_mcp.py
```

```toml
[mcp_servers.eden]
command = "python3"
args = ["/path/to/Eden-plugins/plugins/eden/server/eden_mcp.py"]
env = { EDEN_BASE_URL = "https://eden.fatelabs.ca", EDEN_API_KEY = "${EDEN_API_KEY}" }
```

## Pi

Pi 1.5 and later (`@earendil-works/pi-coding-agent`) has MCP built in. Eden ships a Pi package at `plugins/eden` (`package.json` with a `pi` key, one extension that registers the server, and the skill):

```sh
pi install git:github.com/Fate-Labs-CA/Eden-plugins
```

To install from a clone instead, run `pi install /path/to/Eden-plugins/plugins/eden`. Run on Pi 1.5.2: `pi -e plugins/eden/pi/eden-extension.mjs --mode rpc` reports `eden: connected, 23 tools`. Pi starts the server with its own environment, so `EDEN_API_KEY` and `EDEN_BASE_URL` come from the shell that starts Pi. Run `/mcp` to check.

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you.

Without the package: `pi mcp add eden --env EDEN_BASE_URL=https://eden.fatelabs.ca --env 'EDEN_API_KEY=${EDEN_API_KEY}' -- python3 /path/to/Eden-plugins/plugins/eden/server/eden_mcp.py`, then `pi mcp list`. That writes `~/.pi/agent/mcp.json`, which has the standard `mcpServers` block.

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
      "environment": { "EDEN_API_KEY": "{env:EDEN_API_KEY}", "EDEN_BASE_URL": "https://eden.fatelabs.ca" }
    }
  }
}
```

OpenCode's docs site now shows the servers one level lower, under `mcp.servers`, which is the next config version. If your OpenCode is newer than 1.19 and ignores the server, add that level. Not run on OpenCode: it isn't installed here.

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you.

## Cursor

The same `mcpServers` block, in `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (everywhere).

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you.

Setting `EDEN_WEBHOOK_URL` (https, or http on this machine) pings once each time a build needs a person, finishes or stops. `EDEN_APP_URL` is where a person's links point (default `EDEN_BASE_URL`).

## Gemini CLI

Eden ships a Gemini CLI extension. The manifest is `gemini-extension.json` at the root of this repo (that is where Gemini looks), with `GEMINI.md` as the context file and three commands, `/eden:build`, `/eden:status` and `/eden:stop`.

```sh
gemini extensions install https://github.com/Fate-Labs-CA/Eden-plugins
```

The install asks for your Eden API key (kept in the system keychain) and Eden's address (leave it empty for the hosted Eden, or use `http://127.0.0.1:8787` for Eden on this machine). Change them later with `gemini extensions config eden`. Gemini doesn't hand an extension your whole shell environment: only the two values the extension declares reach the server. Restart Gemini CLI after installing, then run `/extensions list`. To install from a clone instead: `gemini extensions install /path/to/Eden-plugins`. Update with `gemini extensions update eden`.

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you. You can skip the API key at install and let `sign_up` supply it.

Without the extension, add the server to `~/.gemini/settings.json` under `mcpServers` with the block shown under "Any other MCP client".

## Antigravity

Antigravity (Google's agent IDE and `agy` CLI) loads plugins. Eden's is at the root of this repo: `.antigravity-plugin/plugin.json`, `mcp_config.json` (the server), `skills/eden` and `rules/AGENTS.md` (always on).

```sh
agy plugin install https://github.com/Fate-Labs-CA/Eden-plugins
agy plugin list
```

The plugin declares `EDEN_API_KEY` and `EDEN_BASE_URL` as variables, so it installs disabled until you fill them in, and `agy plugin enable eden` turns it on. To install from a clone instead: `agy plugin install /path/to/Eden-plugins`. Check it with `agy plugin validate /path/to/Eden-plugins --strict`.

No key yet? Your agent can sign you up: ask it to call `sign_up` (or `log_in` if you have an account). It gives you a link and a code, you click Allow in Eden, and the key is stored for you. Not run on `agy`: if it will not enable the plugin with `EDEN_API_KEY` empty, add the server by hand (the block under "Without the plugin") with no `EDEN_API_KEY` in its `env`, then call `sign_up`.

Without the plugin, put the server in `~/.gemini/config/mcp_config.json` (every project) or `.agents/mcp_config.json` (one workspace). It has the same `mcpServers` block, with `command`, `args` and `env`.

Checked: Gemini CLI's own `gemini extensions validate` passes, `gemini extensions link` installs it and `gemini mcp list` shows the `eden` server Connected. `.antigravity-plugin/plugin.json` is checked against Antigravity's published schema (https://antigravity.google/schemas/v1/plugin.json) by `tests/test_gemini_antigravity.py`. `agy` itself isn't run here.

## Tools

| Do | Tools |
|---|---|
| Account | `sign_up`, `log_in` |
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

## License

Source available for use with Fate Labs' services only (Eden and Estelle). You may install and run these plugins, unchanged, to connect your coding agent to Fate Labs. No copying, redistribution, resale or use with other services, and no right to the Fate Labs, Eden or Estelle names or logos. See [LICENSE](LICENSE).

Copyright (c) 2026 Honour Systems Inc., doing business as Fate Labs.
