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


class EstelleParityHarnesses(unittest.TestCase):
    """Every host harness that Fate-Labs-CA/estelle-plugins ships has a matching Eden package here."""

    def test_antigravity_manifest_rules_skill_and_mcp(self):
        ag = ROOT / 'plugins' / 'antigravity'
        manifest = load(ag / 'plugin.json')
        self.assertEqual(manifest['name'], 'eden')
        self.assertEqual(manifest['$schema'], 'https://antigravity.google/schemas/v1/plugin.json')
        self.assertTrue((ag / manifest['logo']).is_file())
        self.assertTrue((ag / 'rules' / 'AGENTS.md').is_file())
        self.assertTrue((ag / 'skills' / 'eden' / 'SKILL.md').is_file())
        self.assertTrue((ag / 'server' / 'eden_mcp.py').is_file())
        mcp = load(ag / 'mcp_config.json')['mcpServers']
        self.assertEqual(mcp['eden']['command'], 'python3')
        self.assertEqual(mcp['eden']['args'], ['${PLUGIN_ROOT}/server/eden_mcp.py'])

    @unittest.skipUnless(shutil.which('agy'), 'agy CLI is not installed on this machine')
    def test_agy_plugin_validate_strict_passes(self):
        out = subprocess.run(['agy', 'plugin', 'validate', '--strict', str(ROOT / 'plugins' / 'antigravity')],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_gemini_qwen_kimi_cursor_fx_openclaw_manifests(self):
        # Gemini CLI (root + plugins/gemini)
        for path in (ROOT / 'gemini-extension.json', ROOT / 'plugins' / 'gemini' / 'gemini-extension.json'):
            doc = load(path)
            self.assertEqual(doc['name'], 'eden')
            self.assertEqual(doc['mcpServers']['eden']['command'], 'python3')
        # Qwen Code
        qwen = load(ROOT / 'plugins' / 'qwen' / 'qwen-extension.json')
        self.assertEqual(qwen['name'], 'eden')
        self.assertEqual(qwen['mcpServers']['eden']['command'], 'python3')
        # Kimi Code (root + plugins/kimi)
        for path in (ROOT / 'kimi.plugin.json', ROOT / 'plugins' / 'kimi' / 'kimi.plugin.json'):
            doc = load(path)
            self.assertEqual(doc['name'], 'eden')
            self.assertEqual(doc['mcpServers']['eden']['command'], 'python3')
        # Cursor
        market = load(ROOT / '.cursor-plugin' / 'marketplace.json')
        self.assertEqual(market['plugins'][0]['source'], './plugins/cursor')
        cur = load(ROOT / 'plugins' / 'cursor' / '.cursor-plugin' / 'plugin.json')
        self.assertEqual(cur['name'], 'eden')
        self.assertEqual(load(ROOT / 'plugins' / 'cursor' / 'mcp.json')['mcpServers']['eden']['command'], 'python3')
        # fx (Vercel)
        self.assertEqual(load(ROOT / 'plugins' / 'fx' / 'mcp.json')['mcpServers']['eden']['command'], 'python3')
        # OpenClaw bundle + native
        self.assertEqual(load(ROOT / 'plugins' / 'openclaw' / 'plugin.json')['name'], 'eden')
        self.assertEqual(load(ROOT / 'plugins' / 'openclaw-native' / 'openclaw.plugin.json')['id'], 'eden')
        # DeepSeek Harness (dsh)
        dsh_pkg = load(ROOT / 'plugins' / 'dsh' / 'package.json')
        self.assertIn('dsh-plugin', dsh_pkg['keywords'])
        self.assertEqual(dsh_pkg['version'], '0.3.0')
        self.assertTrue((ROOT / 'plugins' / 'dsh' / 'cordis.patch.yml').is_file())
        # All synced harness manifests are bumped to 0.3.0 and contain no hardcoded localhost default URL
        for manifest_path in (
            ROOT / 'gemini-extension.json',
            ROOT / 'kimi.plugin.json',
            ROOT / 'plugins' / 'antigravity' / 'plugin.json',
            ROOT / 'plugins' / 'gemini' / 'gemini-extension.json',
            ROOT / 'plugins' / 'qwen' / 'qwen-extension.json',
            ROOT / 'plugins' / 'kimi' / 'kimi.plugin.json',
            ROOT / 'plugins' / 'cursor' / '.cursor-plugin' / 'plugin.json',
            ROOT / 'plugins' / 'opencode' / 'package.json',
            ROOT / 'plugins' / 'openclaw' / 'plugin.json',
            ROOT / 'plugins' / 'openclaw-native' / 'package.json',
            ROOT / 'plugins' / 'eden' / '.claude-plugin' / 'plugin.json',
            ROOT / 'plugins' / 'eden' / '.codex-plugin' / 'plugin.json',
            ROOT / 'plugins' / 'eden' / '.grok-plugin' / 'plugin.json',
            ROOT / 'plugins' / 'eden' / 'package.json',
            ROOT / 'package.json',
        ):
            self.assertEqual(load(manifest_path)['version'], '0.3.0', manifest_path)
        for synced_server in ROOT.glob('plugins/*/server/eden_mcp.py'):
            self.assertEqual(synced_server.read_text(), SERVER.read_text(), synced_server)
        for cfg_path in (
            ROOT / 'plugins' / 'eden' / '.mcp.json',
            ROOT / 'plugins' / 'eden' / '.grok-mcp.json',
            ROOT / 'plugins' / 'eden' / 'pi' / 'eden-extension.mjs',
            ROOT / 'plugins' / 'opencode' / 'opencode-eden.mjs',
            ROOT / 'plugins' / 'dsh' / 'cordis.patch.yml',
            ROOT / 'plugins' / 'hermes' / '__init__.py',
            ROOT / 'plugins' / 'openclaw-native' / 'eden-openclaw.mjs',
            ROOT / 'plugins' / 'fx' / 'mcp.json',
        ):
            self.assertNotIn('127.0.0.1:8787', cfg_path.read_text(), cfg_path)

    def test_hermes_and_mini_swe_agent_bridges_work(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('eden_hermes', ROOT / 'plugins' / 'hermes' / '__init__.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        reg = mod.register()
        self.assertEqual(reg['mcp_servers']['eden']['command'], 'python3')
        self.assertTrue(Path(reg['mcp_servers']['eden']['args'][0]).is_file())
        out = subprocess.run(['python3', str(ROOT / 'plugins' / 'mini-swe-agent' / 'eden_cli.py'), 'tools'],
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('start_build:', out.stdout)

    @unittest.skipUnless(shutil.which('node'), 'node is not installed on this machine')
    def test_opencode_openclaw_and_dsh_js_plugins_load_cleanly(self):
        for rel, expr in (
            ('plugins/opencode/opencode-eden.mjs', "JSON.stringify(m.edenConfig({}))"),
            ('plugins/openclaw-native/eden-openclaw.mjs', "JSON.stringify(m.activate({}))"),
            ('plugins/dsh/eden-dsh-plugin.mjs', "JSON.stringify(m.apply())"),
        ):
            script = f"import('{ROOT / rel}').then(m => console.log({expr}))"
            out = subprocess.run(['node', '-e', script], capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            parsed = json.loads(out.stdout)
            self.assertTrue(parsed)


if __name__ == '__main__':
    unittest.main()
