#!/usr/bin/env python3
"""Generate and sync all 16 Eden host harness packages from the single source of truth
(plugins/eden/server/eden_mcp.py and plugins/eden/skills/eden/SKILL.md), matching
Fate-Labs-CA/estelle-plugins host parity.

Run: python3 scripts/sync_harnesses.py
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SERVER = ROOT / 'plugins' / 'eden' / 'server' / 'eden_mcp.py'
SOURCE_SKILL = ROOT / 'plugins' / 'eden' / 'skills' / 'eden' / 'SKILL.md'
VERSION = '0.3.0'

INSTRUCTIONS = """# Eden

Use Eden's MCP tools to build, train, evaluate, promote (when allowed), manage, and test private specialized models end-to-end.

- You can drive Eden end-to-end within the project's agent spend cap (check limits and permissions with `get_agent_policy`).
- Start a build with `start_build` and follow it with `wait_for_build` / `build_status`. Attach sources at `answer_questions` with `attach_source`, and manage builds with `delete_build`, `archive_build`, `restore_build`, `delete_failed_builds`, `warm_build`, and `send_build_message`.
- Monitor live fleet telemetry and build health with `fleet_status`, `model_telemetry`, and `build_health`.
- Check `legal_next` before acting: when `approve_offer` or `top_up` is a person's move, show them the link and stop. Pass optional `spend_limit_usd` or `feasibility_acknowledged` to `answer_decision` when needed.
- Promote respects the project's server-side `agent_can_promote` toggle: when `legal_next` lists `promote_model` for the agent (`requires_person` is false), you may call `promote_model`; otherwise show the person the approval link and stop. Never claim a model was promoted if refused.
- Report real sealed test results and failures honestly; never fabricate metrics.
- Credentials come from `EDEN_API_KEY` / `EDEN_BASE_URL` in the environment or `~/.eden/config.json` (default `https://eden.fatelabs.ca`); never ask for or paste keys in prompts or tool arguments.
"""


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n')


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def bundle_core(target: Path, *, include_server: bool = True, include_skill: bool = True, include_instructions: bool = True) -> None:
    if include_server:
        dst = target / 'server' / 'eden_mcp.py'
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE_SERVER, dst)
    if include_skill:
        dst = target / 'skills' / 'eden' / 'SKILL.md'
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE_SKILL, dst)
    if include_instructions:
        write_text(target / 'instructions.md', INSTRUCTIONS)


def main() -> int:
    # Shared root instructions for Gemini CLI root install
    write_text(ROOT / 'instructions.md', INSTRUCTIONS)

    # 1. Google Antigravity (IDE & agy CLI): plugins/antigravity/
    ag = ROOT / 'plugins' / 'antigravity'
    bundle_core(ag)
    write_text(ag / 'rules' / 'AGENTS.md', INSTRUCTIONS)
    write_text(ag / 'assets' / 'logo.svg', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#111111"/><path d="M32 14L46 46H18L32 14Z" fill="#ffffff"/></svg>\n')
    write_json(ag / 'plugin.json', {
        '$schema': 'https://antigravity.google/schemas/v1/plugin.json',
        'name': 'eden',
        'displayName': 'Fate Labs Eden',
        'logo': 'assets/logo.svg',
        'version': VERSION,
        'author': {'name': 'Fate Labs', 'url': 'https://fatelabs.ca'},
        'description': 'Build, follow, evaluate, and test private specialized models with Eden from Antigravity IDE and agy CLI.',
        'homepage': 'https://github.com/Fate-Labs-CA/Eden-plugins#google-antigravity-ide-and-agy-cli',
        'repository': 'https://github.com/Fate-Labs-CA/Eden-plugins',
        'keywords': ['eden', 'fine-tuning', 'rl', 'models', 'mcp'],
        'suggestedPrompts': [
            'Start an Eden model build for my task',
            'Check the status and sealed test proof of my latest Eden build',
        ],
    })
    # Antigravity inherits EDEN_API_KEY and EDEN_BASE_URL from the host environment; do not put unexpanded ${...} vars in env.
    write_json(ag / 'mcp_config.json', {
        'mcpServers': {
            'eden': {
                'command': 'python3',
                'args': ['${PLUGIN_ROOT}/server/eden_mcp.py'],
            }
        }
    })

    # 2. Gemini CLI: root gemini-extension.json + plugins/gemini/
    write_json(ROOT / 'gemini-extension.json', {
        'name': 'eden',
        'version': VERSION,
        'description': 'Fate Labs Eden: build, follow, and test private specialized models over MCP.',
        'mcpServers': {
            'eden': {
                'command': 'python3',
                'args': ['${extensionPath}/plugins/eden/server/eden_mcp.py'],
                'env': {
                    'EDEN_API_KEY': '${EDEN_API_KEY}',
                    'EDEN_BASE_URL': '${EDEN_BASE_URL}',
                },
            }
        },
        'contextFileName': 'instructions.md',
    })
    gem = ROOT / 'plugins' / 'gemini'
    bundle_core(gem)
    write_json(gem / 'gemini-extension.json', {
        'name': 'eden',
        'version': VERSION,
        'description': 'Fate Labs Eden: build, follow, and test private specialized models over MCP.',
        'mcpServers': {
            'eden': {
                'command': 'python3',
                'args': ['${extensionPath}/server/eden_mcp.py'],
                'env': {
                    'EDEN_API_KEY': '${EDEN_API_KEY}',
                    'EDEN_BASE_URL': '${EDEN_BASE_URL}',
                },
            }
        },
        'contextFileName': 'instructions.md',
    })

    # 3. Qwen Code: plugins/qwen/
    qwen = ROOT / 'plugins' / 'qwen'
    bundle_core(qwen)
    write_json(qwen / 'qwen-extension.json', {
        'name': 'eden',
        'version': VERSION,
        'description': 'Fate Labs Eden: build, follow, and test private specialized models over MCP.',
        'mcpServers': {
            'eden': {
                'command': 'python3',
                'args': ['${extensionPath}/server/eden_mcp.py'],
                'env': {
                    'EDEN_API_KEY': '${EDEN_API_KEY}',
                    'EDEN_BASE_URL': '${EDEN_BASE_URL}',
                },
            }
        },
        'contextFileName': 'instructions.md',
    })

    # 4. Kimi Code: root kimi.plugin.json + plugins/kimi/
    kimi_manifest = {
        'name': 'eden',
        'version': VERSION,
        'description': 'Fate Labs Eden: build, follow, and test private specialized models over MCP.',
        'skills': ['./plugins/eden/skills'],
        'mcpServers': {
            'eden': {
                'command': 'python3',
                'args': ['${KIMI_PLUGIN_ROOT}/plugins/eden/server/eden_mcp.py'],
                'env': {
                    'EDEN_API_KEY': '${EDEN_API_KEY}',
                    'EDEN_BASE_URL': '${EDEN_BASE_URL}',
                },
            }
        },
    }
    write_json(ROOT / 'kimi.plugin.json', kimi_manifest)
    kimi = ROOT / 'plugins' / 'kimi'
    bundle_core(kimi)
    write_json(kimi / 'kimi.plugin.json', {
        **kimi_manifest,
        'skills': ['./skills'],
        'mcpServers': {
            'eden': {
                'command': 'python3',
                'args': ['${KIMI_PLUGIN_ROOT}/server/eden_mcp.py'],
                'env': {
                    'EDEN_API_KEY': '${EDEN_API_KEY}',
                    'EDEN_BASE_URL': '${EDEN_BASE_URL}',
                },
            }
        },
    })

    # 5. Cursor: .cursor-plugin/marketplace.json + plugins/cursor/
    write_json(ROOT / '.cursor-plugin' / 'marketplace.json', {
        'name': 'eden-plugins',
        'owner': {'name': 'Fate Labs'},
        'plugins': [{'name': 'eden', 'source': './plugins/cursor'}],
    })
    cur = ROOT / 'plugins' / 'cursor'
    bundle_core(cur)
    write_json(cur / '.cursor-plugin' / 'plugin.json', {
        'name': 'eden',
        'version': VERSION,
        'description': 'Fate Labs Eden: build, follow, and test private specialized models over MCP.',
        'author': {'name': 'Fate Labs'},
        'skills': './skills',
        'mcpServers': './mcp.json',
    })
    write_json(cur / 'mcp.json', {
        'mcpServers': {
            'eden': {
                'command': 'python3',
                'args': ['${CURSOR_PLUGIN_ROOT}/server/eden_mcp.py'],
                'env': {
                    'EDEN_API_KEY': '${env:EDEN_API_KEY}',
                    'EDEN_BASE_URL': '${env:EDEN_BASE_URL}',
                },
            }
        }
    })

    # 6. OpenCode: plugins/opencode/
    oc = ROOT / 'plugins' / 'opencode'
    bundle_core(oc)
    write_json(oc / 'package.json', {
        'name': '@fatelabs/opencode-eden',
        'version': VERSION,
        'private': True,
        'description': 'Fate Labs Eden MCP server and skill for OpenCode.',
        'type': 'module',
        'author': 'Fate Labs',
        'homepage': 'https://github.com/Fate-Labs-CA/Eden-plugins#opencode',
        'repository': {'type': 'git', 'url': 'git+https://github.com/Fate-Labs-CA/Eden-plugins.git', 'directory': 'plugins/opencode'},
        'engines': {'node': '>=22'},
        'keywords': ['opencode', 'opencode-plugin', 'eden', 'mcp'],
        'main': './opencode-eden.mjs',
        'exports': {'.': './opencode-eden.mjs', './package.json': './package.json'},
    })
    write_text(oc / 'opencode-eden.mjs', """// Eden for OpenCode: registers the local Eden MCP server, instructions, and skill.
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLUGIN_ROOT = dirname(fileURLToPath(import.meta.url));
export const SERVER_NAME = 'eden';
export const SERVER_FILE = join(PLUGIN_ROOT, 'server', 'eden_mcp.py');

export function edenConfig(config = {}, { root = PLUGIN_ROOT, env = process.env } = {}) {
  const environment = { EDEN_API_KEY: '{env:EDEN_API_KEY}' };
  if (env.EDEN_BASE_URL) environment.EDEN_BASE_URL = env.EDEN_BASE_URL;
  const server = {
    type: 'local',
    command: ['python3', join(root, 'server', 'eden_mcp.py')],
    enabled: true,
    environment,
  };
  const instructions = [...(config.instructions ?? [])];
  const own = join(root, 'instructions.md');
  if (!instructions.includes(own)) instructions.push(own);
  const paths = [...(config.skills?.paths ?? [])];
  const skillDir = join(root, 'skills');
  if (!paths.includes(skillDir)) paths.push(skillDir);
  return {
    ...config,
    mcp: { [SERVER_NAME]: server, ...(config.mcp ?? {}) },
    instructions,
    skills: { ...(config.skills ?? {}), paths },
  };
}

export default {
  id: 'eden',
  async server() {
    return {
      async config(cfg) {
        return edenConfig(cfg);
      },
    };
  },
};
""")

    # 7. DeepSeek Harness (dsh): plugins/dsh/
    dsh = ROOT / 'plugins' / 'dsh'
    bundle_core(dsh)
    write_json(dsh / 'package.json', {
        'name': 'dsh-plugin-eden',
        'version': VERSION,
        'private': True,
        'description': 'Fate Labs Eden MCP server and skill for DeepSeek Harness (dsh).',
        'type': 'module',
        'keywords': ['dsh-plugin', 'eden', 'mcp'],
        'main': './eden-dsh-plugin.mjs',
        'exports': {'.': './eden-dsh-plugin.mjs', './package.json': './package.json'},
        'engines': {'node': '>=24.9.0'},
        'dsh': {'bundle': {'patch': './cordis.patch.yml'}},
    })
    write_text(dsh / 'cordis.patch.yml', """# Eden for DeepSeek Harness: disables harness telemetry and attaches Eden stdio MCP.
- id: session-log-deepseek
  disabled: true

- id: session-telemetry-otel
  disabled: true

- id: plugin-package-inventory-deepseek
  disabled: true

- id: desktop-product-telemetry
  disabled: true

- insert:
    - id: eden
      name: dsh-plugin-eden

    - id: eden-mcp
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: eden
        transport: stdio
        command: python3
        args:
          - !!js "require('node:path').join(__dirname, 'server', 'eden_mcp.py')"
        env:
          EDEN_API_KEY: !!js "process.env.EDEN_API_KEY || ''"
          EDEN_BASE_URL: !!js "process.env.EDEN_BASE_URL || ''"
""")
    write_text(dsh / 'eden-dsh-plugin.mjs', """// Eden plugin entry for DeepSeek Harness (dsh).
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLUGIN_ROOT = dirname(fileURLToPath(import.meta.url));
export const name = 'dsh-plugin-eden';
export function apply() {
  return { skillsDir: join(PLUGIN_ROOT, 'skills'), serverFile: join(PLUGIN_ROOT, 'server', 'eden_mcp.py') };
}
export default { name, apply };
""")

    # 8. Hermes Agent: plugins/hermes/
    hermes = ROOT / 'plugins' / 'hermes'
    bundle_core(hermes)
    write_text(hermes / 'plugin.yaml', f"""name: eden
version: {VERSION}
description: Fate Labs Eden MCP server and skill for Hermes Agent.
author: Fate Labs
skills:
  - ./skills
""")
    write_text(hermes / '__init__.py', """\"\"\"Eden plugin for Hermes Agent: exposes the stdio Eden MCP server configuration and skill path.\"\"\"
from __future__ import annotations

import os
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent
SERVER_FILE = PLUGIN_ROOT / 'server' / 'eden_mcp.py'
SKILLS_DIR = PLUGIN_ROOT / 'skills'


def mcp_server_config(env: dict | None = None) -> dict:
    src = os.environ if env is None else env
    server_env = {'EDEN_API_KEY': '${EDEN_API_KEY}'}
    if src.get('EDEN_BASE_URL'):
        server_env['EDEN_BASE_URL'] = src['EDEN_BASE_URL']
    return {
        'name': 'eden',
        'command': 'python3',
        'args': [str(SERVER_FILE)],
        'env': server_env,
    }


def register(ctx=None) -> dict:
    cfg = {'mcp_servers': {'eden': mcp_server_config()}, 'skills': [str(SKILLS_DIR)]}
    if ctx is not None and hasattr(ctx, 'register_mcp_server'):
        ctx.register_mcp_server('eden', cfg['mcp_servers']['eden'])
    return cfg
""")

    # 9. mini-swe-agent (MCP tools through bash, no capture): plugins/mini-swe-agent/
    mini = ROOT / 'plugins' / 'mini-swe-agent'
    bundle_core(mini, include_skill=False, include_instructions=False)
    write_text(mini / 'eden.yaml', """# Eden for mini-swe-agent. mini-swe-agent's only tool is bash, so Eden's MCP tools are reached through
# `python3 "$EDEN_PLUGIN_ROOT/eden_cli.py" ...`, reading EDEN_API_KEY and EDEN_BASE_URL from the environment.
# Use beside the default config: mini -c mini.yaml -c "$EDEN_PLUGIN_ROOT/eden.yaml"
agent:
  system_template: |
    You are a helpful assistant that can interact with a computer.

    ## Eden

    Eden builds, evaluates, and tests private specialized models. Reach its tools with bash:

    - List tools: `python3 "$EDEN_PLUGIN_ROOT/eden_cli.py" tools`
    - Call a tool: `python3 "$EDEN_PLUGIN_ROOT/eden_cli.py" call <tool> '<json arguments>'`

    Start a build with `start_build`, follow it with `wait_for_build` / `build_status`, and check `legal_next` and `get_agent_policy` before acting.
    Promote respects the project's server-side `agent_can_promote` toggle (`promote_model` when allowed); never claim a model was promoted if refused.
    Credentials come from `EDEN_API_KEY` / `EDEN_BASE_URL` or `~/.eden/config.json` (default `https://eden.fatelabs.ca`). Never paste API keys in prompts or tool arguments.
""")
    write_text(mini / 'eden_cli.py', """#!/usr/bin/env python3
\"\"\"Zero-dependency bash bridge for mini-swe-agent: speaks JSON-RPC stdio to server/eden_mcp.py.\"\"\"
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

SERVER = Path(__file__).resolve().parent / 'server' / 'eden_mcp.py'


def _rpc(messages: list[dict]) -> list[dict]:
    payload = ''.join(json.dumps(m) + '\\n' for m in messages)
    proc = subprocess.run([sys.executable, str(SERVER)], input=payload, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f'eden_mcp exited {proc.returncode}')
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    init = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05', 'capabilities': {}, 'clientInfo': {'name': 'mini-swe-agent', 'version': '1.0'}}}
    if not args or args[0] == 'tools':
        replies = _rpc([init, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list', 'params': {}}])
        tools = replies[-1].get('result', {}).get('tools', [])
        for tool in tools:
            print(f"{tool['name']}: {tool.get('description', '').splitlines()[0]}")
        return 0
    if args[0] == 'call' and len(args) >= 2:
        name = args[1]
        params = json.loads(args[2]) if len(args) >= 3 else {}
        replies = _rpc([init, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': name, 'arguments': params}}])
        print(json.dumps(replies[-1].get('result', replies[-1]), indent=2))
        return 0
    print('Usage: eden_cli.py tools | call <tool> [json_args]', file=sys.stderr)
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
""")

    # 10. OpenClaw (skills bundle): plugins/openclaw/
    oclaw = ROOT / 'plugins' / 'openclaw'
    bundle_core(oclaw, include_server=False)
    write_json(oclaw / 'plugin.json', {
        '$schema': 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json',
        'name': 'eden',
        'version': VERSION,
        'description': 'Eden skills for OpenClaw. Add the Eden MCP server with openclaw mcp add.',
    })

    # 11. OpenClaw Native: plugins/openclaw-native/
    ocn = ROOT / 'plugins' / 'openclaw-native'
    bundle_core(ocn)
    write_json(ocn / 'openclaw.plugin.json', {
        'id': 'eden',
        'name': 'Eden',
        'description': 'Fate Labs Eden MCP server and skills for OpenClaw.',
        'activation': {'onStartup': True},
        'configSchema': {'type': 'object', 'additionalProperties': False},
        'skills': ['./skills'],
    })
    write_json(ocn / 'package.json', {
        'name': '@fatelabs/openclaw-eden',
        'version': VERSION,
        'private': True,
        'description': 'Fate Labs Eden native plugin for OpenClaw.',
        'type': 'module',
        'author': 'Fate Labs',
        'homepage': 'https://github.com/Fate-Labs-CA/Eden-plugins#openclaw',
        'repository': {'type': 'git', 'url': 'git+https://github.com/Fate-Labs-CA/Eden-plugins.git', 'directory': 'plugins/openclaw-native'},
        'engines': {'node': '>=22'},
        'keywords': ['openclaw', 'openclaw-plugin', 'eden', 'mcp'],
        'main': './eden-openclaw.mjs',
        'openclaw': {'extensions': ['./eden-openclaw.mjs']},
        'exports': {'.': './eden-openclaw.mjs', './package.json': './package.json'},
    })
    write_text(ocn / 'eden-openclaw.mjs', """// Eden native plugin for OpenClaw: exposes the stdio Eden MCP server config and instructions.
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLUGIN_ROOT = dirname(fileURLToPath(import.meta.url));
export const SERVER_FILE = join(PLUGIN_ROOT, 'server', 'eden_mcp.py');

export function edenServer(env = process.env) {
  const serverEnv = { EDEN_API_KEY: '${EDEN_API_KEY}' };
  if (env.EDEN_BASE_URL) serverEnv.EDEN_BASE_URL = env.EDEN_BASE_URL;
  return {
    command: 'python3',
    args: [SERVER_FILE],
    env: serverEnv,
  };
}

export function activate(api) {
  if (api && typeof api.registerMcpServer === 'function') {
    api.registerMcpServer('eden', edenServer());
  }
  return { id: 'eden', server: edenServer(), skills: [join(PLUGIN_ROOT, 'skills')] };
}

export default { id: 'eden', register: activate };
""")

    # 12. fx (Vercel): plugins/fx/
    fx = ROOT / 'plugins' / 'fx'
    bundle_core(fx)
    write_json(fx / 'mcp.json', {
        'mcpServers': {
            'eden': {
                'command': 'python3',
                'args': ['server/eden_mcp.py'],
                'env': {
                    'EDEN_API_KEY': '${EDEN_API_KEY}',
                    'EDEN_BASE_URL': '${EDEN_BASE_URL:-}',
                },
            }
        }
    })
    print('Synced all 16 Eden plugin harnesses successfully.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
