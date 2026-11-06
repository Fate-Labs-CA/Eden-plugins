"""The install steps in the README, run for real in throwaway config folders. Nothing touches your own setup.

Claude Code reports its own handshake with `claude mcp list`. Codex reports its own through its app server.
A client that isn't on this machine is skipped, and the skip says so. No model is called, so these cost nothing.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENV = {'EDEN_API_KEY': 'edk_' + 'k' * 43, 'EDEN_BASE_URL': 'http://127.0.0.1:9'}


def run(*command, env, timeout=60):
    return subprocess.run(command, capture_output=True, text=True, env=env, timeout=timeout)


@unittest.skipUnless(shutil.which('claude'), 'Claude Code is not installed on this machine')
class ClaudeCode(unittest.TestCase):
    def test_validate_install_and_connect(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, **ENV, 'CLAUDE_CONFIG_DIR': home}
            self.assertEqual(run('claude', 'plugin', 'validate', str(ROOT / 'plugins/eden'), env=env).returncode, 0)
            self.assertEqual(run('claude', 'plugin', 'validate', str(ROOT), env=env).returncode, 0)
            added = run('claude', 'plugin', 'marketplace', 'add', str(ROOT), env=env)
            self.assertEqual(added.returncode, 0, added.stderr)
            installed = run('claude', 'plugin', 'install', 'eden@eden-plugins', env=env)
            self.assertEqual(installed.returncode, 0, installed.stderr)
            health = run('claude', 'mcp', 'list', env=env).stdout
            line = next(line for line in health.splitlines() if 'plugin:eden:eden' in line)
            self.assertIn('Connected', line)
            self.assertNotIn(ENV['EDEN_API_KEY'], health)


@unittest.skipUnless(shutil.which('codex'), 'Codex is not installed on this machine')
class Codex(unittest.TestCase):
    def status(self, env):
        """Ask Codex's own app server for the tools it got from our server."""
        server = subprocess.Popen(['codex', 'app-server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
        try:
            server.stdin.write(json.dumps({'id': 1, 'method': 'initialize', 'params': {'clientInfo': {'name': 'eden-test', 'version': '1'}}}) + '\n')
            server.stdin.write(json.dumps({'method': 'initialized'}) + '\n')
            server.stdin.write(json.dumps({'id': 2, 'method': 'mcpServerStatus/list', 'params': {}}) + '\n')
            server.stdin.flush()
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                line = server.stdout.readline()
                if line and json.loads(line).get('id') == 2:
                    return json.loads(line)['result']['data']
            self.fail('Codex did not report its MCP servers')
        finally:
            server.kill()
            server.wait()
            for stream in (server.stdin, server.stdout):
                stream.close()

    def test_plugin_install_and_connect(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, **ENV, 'CODEX_HOME': home}
            self.assertEqual(run('codex', 'plugin', 'marketplace', 'add', str(ROOT), env=env).returncode, 0)
            added = run('codex', 'plugin', 'add', 'eden@eden-plugins', env=env)
            self.assertEqual(added.returncode, 0, added.stderr)
            eden = next(item for item in self.status(env) if item['name'] == 'eden')
            self.assertEqual(eden['serverInfo']['name'], 'eden')
            self.assertIn('start_build', eden['tools'])
            self.assertFalse([name for name in eden['tools'] if 'promote' in name])
            self.assertTrue(list(Path(home).rglob('skills/eden/SKILL.md')))

    def test_plain_mcp_setup_for_any_client(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, **ENV, 'CODEX_HOME': home}
            added = run('codex', 'mcp', 'add', 'eden', '--env', 'EDEN_API_KEY=' + ENV['EDEN_API_KEY'], '--env', 'EDEN_BASE_URL=' + ENV['EDEN_BASE_URL'],
                        '--', 'python3', str(ROOT / 'plugins/eden/server/eden_mcp.py'), env=env)
            self.assertEqual(added.returncode, 0, added.stderr)
            self.assertIn('start_build', next(item for item in self.status(env) if item['name'] == 'eden')['tools'])


if __name__ == '__main__':
    unittest.main()
