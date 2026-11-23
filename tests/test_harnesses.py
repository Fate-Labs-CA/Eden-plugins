"""The Grok and Pi packages, and the harness docs, checked as files. No client is needed and nothing is installed.

Every manifest must parse and must start the one Eden MCP server, plugins/eden/server/eden_mcp.py.
"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import os
import unittest

ROOT = Path(__file__).resolve().parents[1]
EDEN = ROOT / 'plugins' / 'eden'
SERVER = EDEN / 'server' / 'eden_mcp.py'


def load(path):
    return json.loads(path.read_text())


class Grok(unittest.TestCase):
    def test_manifest_points_at_skills_and_the_mcp_file(self):
        manifest = load(EDEN / '.grok-plugin' / 'plugin.json')
        self.assertRegex(manifest['name'], r'^[a-z0-9]+(-[a-z0-9]+)*$')  # Grok's rule: lowercase, digits, hyphens
        self.assertLessEqual(len(manifest['name']), 64)
        self.assertTrue((EDEN / manifest['skills']).is_dir())
        self.assertTrue((EDEN / manifest['mcpServers']).is_file())
        self.assertTrue((EDEN / 'skills' / 'eden' / 'SKILL.md').is_file())

    def test_mcp_file_starts_the_one_server(self):
        servers = load(EDEN / '.grok-mcp.json')['mcpServers']
        self.assertEqual(list(servers), ['eden'])
        eden = servers['eden']
        self.assertEqual(eden['command'], 'python3')
        self.assertEqual(eden['args'], ['${GROK_PLUGIN_ROOT}/server/eden_mcp.py'])
        self.assertTrue(SERVER.is_file())
        self.assertNotRegex(json.dumps(eden), r'edk_[A-Za-z0-9]{8}')  # no key in a file

    def test_marketplace_lists_the_plugin_folder(self):
        market = load(ROOT / '.grok-plugin' / 'marketplace.json')
        self.assertEqual([plugin['name'] for plugin in market['plugins']], ['eden'])
        source = market['plugins'][0]['source']
        self.assertEqual(source['type'], 'local')
        self.assertTrue((ROOT / source['path'] / '.grok-plugin' / 'plugin.json').is_file())

    @unittest.skipUnless(shutil.which('grok'), 'Grok Build is not installed on this machine')
    def test_grok_validates_and_installs_it(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, 'GROK_HOME': home}
            def run(*command):
                return subprocess.run(command, capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(run('grok', 'plugin', 'validate', str(EDEN)).returncode, 0)
            self.assertEqual(run('grok', 'plugin', 'marketplace', 'add', str(ROOT)).returncode, 0)
            installed = run('grok', 'plugin', 'install', 'eden', '--trust')
            self.assertEqual(installed.returncode, 0, installed.stderr)
            self.assertEqual(run('grok', 'plugin', 'enable', 'eden').returncode, 0)
            self.assertIn('MCP servers', run('grok', 'plugin', 'details', 'eden').stdout)


class Pi(unittest.TestCase):
    def test_package_manifests_name_the_extension_and_skills(self):
        for package, base in ((EDEN / 'package.json', EDEN), (ROOT / 'package.json', ROOT)):
            manifest = load(package)
            self.assertIn('pi-package', manifest['keywords'])
            self.assertEqual(len(manifest['pi']['extensions']), 1)
            self.assertTrue((base / manifest['pi']['extensions'][0]).is_file())
            self.assertTrue((base / manifest['pi']['skills'][0] / 'eden' / 'SKILL.md').is_file())
        self.assertEqual(load(EDEN / 'package.json')['pi']['extensions'], ['./pi/eden-extension.mjs'])
        self.assertEqual(load(ROOT / 'package.json')['pi']['extensions'], ['./plugins/eden/pi/eden-extension.mjs'])

    @unittest.skipUnless(shutil.which('node'), 'node is not installed on this machine')
    def test_extension_registers_the_one_server(self):
        script = ("import('%s').then(m => { const seen = []; m.default({ registerMcpServer: (n, c) => seen.push([n, c]) });"
                  " console.log(JSON.stringify(seen)); })") % (EDEN / 'pi' / 'eden-extension.mjs')
        out = subprocess.run(['node', '-e', script], capture_output=True, text=True, timeout=30, env={**os.environ, 'EDEN_API_KEY': 'edk_' + 'k' * 43})
        self.assertEqual(out.returncode, 0, out.stderr)
        (name, config), = json.loads(out.stdout)
        self.assertEqual(name, 'eden')
        self.assertEqual(config['command'], 'python3')
        self.assertEqual(config['args'], [str(SERVER)])
        self.assertEqual(config['env']['EDEN_API_KEY'], '${EDEN_API_KEY}')  # a reference, never the key
        self.assertNotIn('edk_', json.dumps(config))

    @unittest.skipUnless(shutil.which('pi'), 'Pi is not installed on this machine')
    def test_pi_connects_to_the_server_by_mcp_add(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, 'PI_CODING_AGENT_DIR': home, 'EDEN_API_KEY': 'edk_' + 'k' * 43, 'EDEN_BASE_URL': 'http://127.0.0.1:9'}
            added = subprocess.run(['pi', 'mcp', 'add', 'eden', '--env', 'EDEN_BASE_URL=http://127.0.0.1:9', '--env', 'EDEN_API_KEY=${EDEN_API_KEY}',
                                    '--', 'python3', str(SERVER)], capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(added.returncode, 0, added.stderr)
            listed = subprocess.run(['pi', 'mcp', 'list'], capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(listed.returncode, 0, listed.stdout + listed.stderr)
            self.assertRegex(listed.stdout, r'eden: connected, \d+ tools')


class Docs(unittest.TestCase):
    def test_readme_lists_estelle_before_every_other_host(self):
        readme = (ROOT / 'README.md').read_text()
        self.assertLess(readme.index('## Estelle first'), readme.index('## First, get a key'))
        table = readme[readme.index('## Estelle first'):readme.index('## First, get a key')]
        first_row = [line for line in table.splitlines() if line.startswith('|')][2]
        self.assertIn('Claude Code', first_row)  # the hosts follow Estelle's own order, and the column before them is Estelle's
        self.assertIn('| Host | Estelle | Eden |', table)
        self.assertIn('docs/use-your-eden-model.md', readme)

    def test_every_snippet_json_parses_and_no_key_is_pasted(self):
        text = (ROOT / 'docs' / 'use-your-eden-model.md').read_text()
        blocks = re.findall(r'```json\n(.*?)```', text, re.S)
        self.assertGreaterEqual(len(blocks), 4)
        for block in blocks:
            json.loads(block)
        self.assertNotRegex(text, r'edk_[A-Za-z0-9]{8}')
        self.assertNotRegex(text, r'sk-[A-Za-z0-9]{8}')

    def test_estelle_is_the_first_heading_of_the_snippets(self):
        text = (ROOT / 'docs' / 'use-your-eden-model.md').read_text()
        self.assertEqual(re.findall(r'^## (.+)$', text, re.M)[0], 'Estelle')


if __name__ == '__main__':
    unittest.main()
