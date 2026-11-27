#!/usr/bin/env python3
"""Zero-dependency bash bridge for mini-swe-agent: speaks JSON-RPC stdio to server/eden_mcp.py."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

SERVER = Path(__file__).resolve().parent / 'server' / 'eden_mcp.py'


def _rpc(messages: list[dict]) -> list[dict]:
    payload = ''.join(json.dumps(m) + '\n' for m in messages)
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
