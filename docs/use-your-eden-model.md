# Use your Eden model in your coding agent

Eden's gateway answers two formats for a promoted model:

- OpenAI Chat Completions: `BASE/v1/chat/completions`. Set the client's base URL to `BASE/v1`.
- Anthropic Messages: `BASE/v1/messages`. Set the client's base URL to `BASE`.

It also answers the OpenAI Responses API (`/v1/responses`, added to Eden on 2026-11-23), so clients that only speak Responses, such as Codex, can use it. That route has not yet been run against a live harness.

Eden's integration prompt (`integration_prompts`) tells you your own values. The snippets below read them from three environment variables, so no key is ever pasted into a file:

```sh
export EDEN_MODEL_BASE_URL=http://127.0.0.1:8790    # your gateway, without /v1
export EDEN_MODEL_ID=my-eden-model                  # the model id Eden gave you
export EDEN_MODEL_API_KEY=...                       # your project's gateway key
```

Where a client's file can't read an environment variable, the snippet says so and you type the URL and id in. Never type the key.

Not run here: no snippet below was run against a live Eden gateway, since none was serving. Each was checked against the client's own docs or its released config types (sources in the research note). Check yours with one short prompt before you rely on it.

## Estelle

Estelle has no model of its own. It runs inside the coding agent you already use, so use the snippet for that agent below. Estelle's tools and memory then work with your Eden model as they do with any other.

## OpenCode

`opencode.json` (global: `~/.config/opencode/opencode.json`). Checked against `@opencode-ai/sdk` 1.19.6 types (`ProviderConfig`: `npm`, `options.baseURL`, `options.apiKey`, `models`).

```json
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "eden": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Eden",
      "options": { "baseURL": "http://127.0.0.1:8790/v1", "apiKey": "{env:EDEN_MODEL_API_KEY}" },
      "models": { "my-eden-model": { "name": "My Eden model" } }
    }
  },
  "model": "eden/my-eden-model"
}
```

## Pi

`~/.pi/agent/models.json`. Checked against Pi 1.6.0's `docs/models.md` and `docs/models-configuration.md`. `$NAME` reads the environment.

```json
{
  "$schema": "https://pi.dev/schemas/models.schema.json",
  "providers": {
    "eden": {
      "baseUrl": "http://127.0.0.1:8790/v1",
      "api": "openai-completions",
      "apiKey": "$EDEN_MODEL_API_KEY",
      "models": [{ "id": "my-eden-model", "name": "My Eden model", "contextWindow": 32768 }]
    }
  }
}
```

For the Anthropic format, use `"baseUrl": "http://127.0.0.1:8790"` and `"api": "anthropic-messages"`. Pick the model with `/model`. Set `contextWindow` to what your model was trained for: Pi assumes 128000.

## Grok Build

`~/.grok/config.toml`. Checked against xAI's `11-custom-models.md` and `config-reference`. Project `.grok/config.toml` files ignore `[model.*]`, so this goes in the user file.

```toml
[models]
default = "eden"

[model.eden]
model = "my-eden-model"
name = "My Eden model"
base_url = "http://127.0.0.1:8790/v1"
env_key = "EDEN_MODEL_API_KEY"
api_backend = "chat_completions"
context_window = 32768
```

For the Anthropic format, set `base_url = "http://127.0.0.1:8790/v1"` and `api_backend = "messages"`. xAI's example for that backend passes the key through `extra_headers = { "x-api-key" = "..." }` instead of `env_key`, so check which one your Grok version sends. `grok inspect` shows what was loaded.

## Kimi Code

`~/.kimi-code/config.toml` (move it with `KIMI_CODE_HOME`). Kimi does not read provider keys from the shell, so the key is named by `api_key_env` only if your version accepts it; the provider page says to set exactly one of `api_key` or `api_key_env`.

```toml
default_model = "eden"

[providers.eden]
type = "openai"
base_url = "http://127.0.0.1:8790/v1"
api_key_env = "EDEN_MODEL_API_KEY"

[models."eden"]
provider = "eden"
model = "my-eden-model"
max_context_size = 32768
```

Older docs call the type `openai_legacy`. Use whichever `/provider` in your Kimi accepts. Kimi also has an `anthropic` type for the Messages format.

## Codex

`~/.codex/config.toml` (project `.codex/config.toml` files ignore providers). Codex's docs show only `wire_api = "responses"`. Eden's gateway answers `/v1/responses` since 2026-11-23 (not yet run with Codex itself):

```toml
model = "my-eden-model"
model_provider = "eden"

[model_providers.eden]
name = "Eden"
base_url = "http://127.0.0.1:8790/v1"
env_key = "EDEN_MODEL_API_KEY"
wire_api = "responses"
```

`codex --oss` is only for the built-in `ollama` and `lmstudio` providers (`oss_provider` in config), not for a custom one. `wire_api = "chat"` was deprecated; whether current Codex still accepts it is unconfirmed.

## Cursor

Settings, Models: turn on "Override OpenAI Base URL", enter `http://127.0.0.1:8790/v1`, paste your key into the OpenAI API key field, and add `my-eden-model` as a custom model. There is no file for this. Cursor's servers make the request, so a gateway on `127.0.0.1` is not reachable: use a public URL. The override is global to the OpenAI-family models, and staff have said Agent mode is unreliable with it (the model field can be dropped, giving a 400).

## Claude Code

```sh
export ANTHROPIC_BASE_URL=http://127.0.0.1:8790
export ANTHROPIC_AUTH_TOKEN=$EDEN_MODEL_API_KEY
export ANTHROPIC_MODEL=my-eden-model
claude
```

Anthropic's gateway docs say it "doesn't support routing Claude Code to non-Claude models through any gateway." The variables above are how Claude Code reaches any Anthropic-format gateway, and may work, but Anthropic does not support this use. Claude Code also sends request fields an open-model server may reject; `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS=1` is the documented switch for "Extra inputs are not permitted" errors.

## Crush

`crush.json` (project) or `~/.config/crush/crush.json`:

```json
{
  "$schema": "https://charm.land/crush.json",
  "providers": {
    "eden": {
      "name": "Eden",
      "type": "completions",
      "base_url": "http://127.0.0.1:8790/v1",
      "api_key": "$EDEN_MODEL_API_KEY",
      "models": [{ "id": "my-eden-model", "name": "My Eden model", "context_window": 32768 }]
    }
  }
}
```

Use `"type": "messages"` and `"base_url": "http://127.0.0.1:8790"` for the Anthropic format. The README names `completions`, `messages` and `responses` as current types and still accepts `openai-compat` and `anthropic`. The `context_window` model key is from Crush's config docs and was not re-checked.

## Qwen Code

`~/.qwen/settings.json`. Checked against Qwen Code's `model-providers.md`.

```json
{
  "modelProviders": {
    "openai": [
      { "id": "my-eden-model", "name": "My Eden model", "envKey": "EDEN_MODEL_API_KEY", "baseUrl": "http://127.0.0.1:8790/v1" }
    ]
  },
  "security": { "auth": { "selectedType": "openai" } },
  "model": { "name": "my-eden-model" }
}
```

## Aider

```sh
export OPENAI_API_BASE=$EDEN_MODEL_BASE_URL/v1
export OPENAI_API_KEY=$EDEN_MODEL_API_KEY
aider --model openai/$EDEN_MODEL_ID
```

Aider's docs do not mention MCP, so it can use your Eden model but not the Eden MCP server.

## Cline, Roo Code, Continue, Goose, Gemini CLI

- **Cline and Roo Code:** choose the "OpenAI Compatible" provider in settings, then enter base URL `http://127.0.0.1:8790/v1`, your key and `my-eden-model`. There is no config file for this that we confirmed.
- **Continue:** in `~/.continue/config.yaml`, a `models:` entry with `provider: openai`, `model: my-eden-model`, `apiBase: http://127.0.0.1:8790/v1` and an `apiKey`. From search results of Continue's docs; not read in full.
- **Goose:** a JSON file in `~/.config/goose/custom_providers/` with `engine: "openai"`, `base_url`, `api_key_env` and `models`. Sources disagree on whether `base_url` is the host or the full chat completions URL, so test it.
- **Gemini CLI:** no official custom-model setting. Community guides set `GOOGLE_GEMINI_BASE_URL` and need a translating gateway in front, which Eden does not provide.
