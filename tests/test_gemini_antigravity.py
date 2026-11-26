"""The Gemini CLI extension and the Antigravity plugin, checked as files against each host's documented format.

Gemini: https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/reference.md (manifest at the repo root).
Antigravity: https://antigravity.google/docs/build-plugins (plugin.json, mcp_config.json, skills/, rules/).
Neither CLI is needed. If one is installed, its own validator also runs.
"""
import json
import socket
import urllib.request
from pathlib import Path
import re
import shutil
import subprocess
try:
    import jsonschema
except ImportError:
    jsonschema = None
try:
    import tomllib  # Python 3.11 and later
except ImportError:
    tomllib = None
import unittest

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / 'plugins' / 'eden' / 'server' / 'eden_mcp.py'
KEBAB = r'^[a-z0-9]+(-[a-z0-9]+)*$'


def load(path):
    return json.loads(path.read_text())


class GeminiCli(unittest.TestCase):
    manifest = load(ROOT / 'gemini-extension.json')

    def test_manifest_fields_are_the_documented_ones(self):
        allowed = {'name', 'version', 'description', 'migratedTo', 'mcpServers', 'contextFileName', 'excludeTools', 'plan', 'settings', 'themes'}
        self.assertLessEqual(set(self.manifest), allowed)
        self.assertRegex(self.manifest['name'], KEBAB)
        self.assertTrue(self.manifest['version'] and self.manifest['description'])
        self.assertNotIn('trust', json.dumps(self.manifest))  # the docs: every MCP option except trust

    def test_starts_the_one_server_with_no_key_in_the_file(self):
        (name, server), = self.manifest['mcpServers'].items()
        self.assertEqual(name, 'eden')
        self.assertEqual(server['command'], 'python3')
        self.assertEqual(''.join(server['args']), '${extensionPath}${/}plugins${/}eden${/}server${/}eden_mcp.py')
        self.assertTrue(SERVER.is_file())
        self.assertEqual(server['env']['EDEN_API_KEY'], '$EDEN_API_KEY')
        self.assertNotRegex(json.dumps(self.manifest), r'edk_[A-Za-z0-9]{8}')

    def test_key_is_a_sensitive_setting(self):
        by_env = {s['envVar']: s for s in self.manifest['settings']}
        self.assertTrue(by_env['EDEN_API_KEY']['sensitive'])  # keychain, obscured in the UI
        self.assertIn('EDEN_BASE_URL', by_env)  # extensions only pass through what settings declare
        for s in by_env.values():
            self.assertEqual(set(s), {'name', 'description', 'envVar', 'sensitive'})

    def test_context_file_exists_and_imports_the_skill(self):
        context = ROOT / self.manifest['contextFileName']
        text = context.read_text()
        self.assertIn('cancel_build', text)
        imported = re.findall(r'^@(\./\S+)$', text, re.M)
        self.assertEqual(imported, ['./plugins/eden/skills/eden/SKILL.md'])
        self.assertTrue((ROOT / imported[0]).is_file())

    @unittest.skipIf(tomllib is None, 'needs Python 3.11 for tomllib')
    def test_commands_are_toml_with_a_prompt(self):
        found = sorted((ROOT / 'commands').rglob('*.toml'))
        self.assertEqual([p.relative_to(ROOT / 'commands').as_posix() for p in found], ['eden/build.toml', 'eden/status.toml', 'eden/stop.toml'])
        for path in found:
            data = tomllib.loads(path.read_text())
            self.assertLessEqual(set(data), {'prompt', 'description'})
            self.assertTrue(data['prompt'].strip() and data['description'].strip())
        self.assertIn('{{args}}', tomllib.loads((ROOT / 'commands/eden/build.toml').read_text())['prompt'])

    @unittest.skipUnless(shutil.which('gemini'), 'Gemini CLI is not installed on this machine')
    def test_gemini_links_it(self):
        out = subprocess.run(['gemini', 'extensions', 'validate', str(ROOT)], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)


class Antigravity(unittest.TestCase):
    manifest = load(ROOT / '.antigravity-plugin' / 'plugin.json')

    def test_manifest_has_every_marketplace_field(self):
        m = self.manifest
        self.assertEqual(m['$schema'], 'https://antigravity.google/schemas/v1/plugin.json')
        self.assertRegex(m['name'], KEBAB)
        for key in ('displayName', 'description', 'version', 'logo', 'author'):
            self.assertTrue(m[key], key)
        self.assertTrue(1 <= len(m['suggestedPrompts']) <= 3)
        self.assertTrue((ROOT / m['logo']).is_file())

    def test_mcp_config_starts_the_one_server_and_declares_the_key_as_a_variable(self):
        (name, server), = load(ROOT / 'mcp_config.json')['mcpServers'].items()
        self.assertEqual(name, 'eden')
        self.assertEqual(server['command'], 'python3')
        self.assertEqual(server['args'], ['${PLUGIN_ROOT}/plugins/eden/server/eden_mcp.py'])
        declared = {v['name'] for v in server['variables']}
        self.assertEqual(declared, {'EDEN_API_KEY', 'EDEN_BASE_URL'})
        for var in declared:
            self.assertEqual(server['env'][var], '${%s}' % var)
        self.assertNotRegex(json.dumps(server), r'edk_[A-Za-z0-9]{8}')

    def test_skill_is_valid_and_the_same_as_the_shared_one(self):
        skill = ROOT / 'skills' / 'eden' / 'SKILL.md'
        front = re.match(r'---\nname: (.+)\ndescription: (.+)\n---\n', skill.read_text())
        self.assertEqual(front.group(1), 'eden')  # must match the folder name
        self.assertRegex(front.group(1), KEBAB)
        self.assertTrue(1 <= len(front.group(2)) <= 1024)
        self.assertEqual(skill.read_text(), (ROOT / 'plugins/eden/skills/eden/SKILL.md').read_text())

    def test_rule_names_cancel_build_and_the_person_only_promote(self):
        text = (ROOT / 'rules' / 'AGENTS.md').read_text()
        self.assertTrue(not text.startswith('---'))  # the always-on rule takes no frontmatter
        self.assertIn('cancel_build', text)
        self.assertIn('Promote is a person', text)

    @unittest.skipUnless(shutil.which('agy'), 'Antigravity CLI (agy) is not installed on this machine')
    def test_agy_validates_it(self):
        out = subprocess.run(['agy', 'plugin', 'validate', str(ROOT), '--strict'], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)


class Branding(unittest.TestCase):
    """The name a host shows is "Fate Labs Eden"; the machine id stays `eden` so installs and /eden:* commands keep working."""

    def test_display_name_and_machine_id(self):
        self.assertEqual(load(ROOT / '.antigravity-plugin' / 'plugin.json')['displayName'], 'Fate Labs Eden')
        self.assertEqual(load(ROOT / '.antigravity-plugin' / 'plugin.json')['name'], 'eden')
        self.assertEqual(load(ROOT / 'gemini-extension.json')['name'], 'eden')
        self.assertTrue(load(ROOT / 'gemini-extension.json')['description'].startswith('Fate Labs Eden'))
        self.assertTrue((ROOT / 'README.md').read_text().startswith('# Fate Labs Eden'))

    def test_logo_is_the_fate_labs_mark(self):
        svg = (ROOT / 'assets' / 'logo.svg').read_text()
        self.assertIn('<title>Fate Labs</title>', svg)
        png = (ROOT / 'assets' / 'logo.png').read_bytes()
        self.assertEqual(png[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(int.from_bytes(png[16:20], 'big'), 512)
        self.assertEqual(int.from_bytes(png[20:24], 'big'), 512)

    def test_default_is_the_hosted_eden_everywhere(self):
        self.assertIn("DEFAULT_URL = 'https://eden.fatelabs.ca'", SERVER.read_text())
        for path in ('plugins/eden/.mcp.json', 'plugins/eden/.grok-mcp.json', 'plugins/eden/.codex-mcp.json', 'plugins/eden/pi/eden-extension.mjs'):
            text = (ROOT / path).read_text()
            self.assertNotIn('127.0.0.1', text, path)
        self.assertNotIn('is private', (ROOT / 'README.md').read_text())
        self.assertNotIn("founder's", (ROOT / 'README.md').read_text())

    def test_no_key_starts_cleanly_and_refuses(self):
        env = {'PATH': '/usr/bin:/bin', 'EDEN_BASE_URL': 'https://eden.fatelabs.ca'}
        lines = [json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05', 'capabilities': {}, 'clientInfo': {'name': 't', 'version': '0'}}}),
                 json.dumps({'jsonrpc': '2.0', 'method': 'notifications/initialized'}),
                 json.dumps({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}),
                 json.dumps({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'list_builds', 'arguments': {}}})]
        out = subprocess.run(['python3', str(SERVER)], input='\n'.join(lines) + '\n', capture_output=True, text=True, timeout=30, env=env)
        replies = {json.loads(l)['id']: json.loads(l) for l in out.stdout.splitlines() if l.strip()}
        self.assertGreater(len(replies[2]['result']['tools']), 10)
        self.assertTrue(replies[3]['result']['isError'])
        self.assertIn('no_api_key', json.dumps(replies[3]))


class AntigravitySchema(unittest.TestCase):
    URL = 'https://antigravity.google/schemas/v1/plugin.json'

    @unittest.skipIf(jsonschema is None, 'needs the jsonschema package (pip install jsonschema)')
    def test_plugin_json_matches_antigravitys_published_schema(self):
        try:
            with urllib.request.urlopen(self.URL, timeout=20) as reply:
                schema = json.load(reply)
        except (OSError, socket.timeout) as error:
            self.skipTest('could not fetch %s: %s' % (self.URL, error))
        manifest = load(ROOT / '.antigravity-plugin' / 'plugin.json')
        self.assertEqual(manifest['$schema'], self.URL)
        jsonschema.Draft202012Validator.check_schema(schema)
        errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(manifest), key=str)
        self.assertEqual(errors, [])
        self.assertTrue((ROOT / manifest['logo']).is_file())


class ServerHasTheTool(unittest.TestCase):
    def test_cancel_build_is_a_tool(self):
        self.assertIn("'cancel_build': _tool(", SERVER.read_text())


class Readme(unittest.TestCase):
    def test_both_hosts_are_in_the_table_and_have_sections(self):
        text = (ROOT / 'README.md').read_text()
        for host in ('Gemini CLI', 'Antigravity'):
            self.assertRegex(text, r'\| %s \|' % host)
            self.assertIn('## %s' % host, text)
        self.assertIn('gemini extensions install https://github.com/Fate-Labs-CA/Eden-plugins', text)
        self.assertIn('agy plugin install https://github.com/Fate-Labs-CA/Eden-plugins', text)


if __name__ == '__main__':
    unittest.main()
