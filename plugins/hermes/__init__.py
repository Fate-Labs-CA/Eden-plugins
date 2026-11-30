"""Eden plugin for Hermes Agent: exposes the stdio Eden MCP server configuration and skill path."""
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
