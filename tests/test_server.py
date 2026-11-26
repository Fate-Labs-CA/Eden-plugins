"""The real server process over real stdio, against a small stand-in for Eden's REST API. Standard library only.

The stand-in proves what the client sends. The main Eden repo runs this same server against the real factory.
"""
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / 'plugins' / 'eden' / 'server' / 'eden_mcp.py'
KEY = 'edk_' + 'k' * 43
PROJECT = 'p' * 32
BUILD = 'b' * 32
FILES = {'model.bin': b'weights', 'nested/config.json': b'{}'}


def digest(files):
    value = hashlib.sha256()
    for name in sorted(files, key=lambda item: item.split('/')):
        value.update(name.encode() + b'\0' + files[name])
    return value.hexdigest()


class Eden(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(('127.0.0.1', 0), Handler)
        self.seen, self.fail_next, self.files, self.sha, self.cut = [], 0, dict(FILES), digest(FILES), False
        self.fleet_refusal = None
        self.progress = {'id': BUILD, 'state': 'waiting', 'active_job': None, 'waiting_for': 'approve_offer', 'choices': ['approve', 'revise']}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _send(self, status, document):
        data = json.dumps(document).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _handle(self):
        length = int(self.headers.get('Content-Length') or 0)
        body = json.loads(self.rfile.read(length)) if length else None
        server = self.server
        server.seen.append((self.command, self.path, body, self.headers.get('Authorization')))
        if server.fail_next:
            server.fail_next -= 1
            return self._send(500, {'error': 'internal_error'})
        if self.headers.get('Authorization') != 'Bearer ' + KEY:
            return self._send(401, {'error': 'invalid_api_key', 'message': 'That API key is not valid.'})
        path = self.path.split('?')[0]
        base = f'/api/projects/{PROJECT}'
        if path == '/api/me':
            return self._send(200, {'project_id': PROJECT})
        if path == f'{base}/build-orders' and self.command == 'POST':
            return self._send(201, {'order': {'id': BUILD}, 'job': {'id': 'j' * 32}})
        if path == f'{base}/build-orders/{BUILD}/progress':
            return self._send(200, server.progress)
        if path == f'{base}/build-orders/{BUILD}/events':
            return self._send(200, {'events': [{'sequence': 5}], 'next_cursor': 5})
        if path == f'{base}/build-orders/{BUILD}/decisions':
            if body['station'].lower() == 'promote':
                return self._send(403, {'error': 'promote_requires_person', 'message': 'Only a person can promote a model.'})
            return self._send(201, {'order': {'id': BUILD}, 'job': {'id': 'j' * 32}})
        if path == f'{base}/build-orders/{BUILD}/package':
            return self._send(200, {'order_id': BUILD, 'model': 'm', 'sha256': server.sha, 'total_bytes': sum(map(len, server.files.values())),
                                    'files': [{'path': name, 'bytes': len(data)} for name, data in server.files.items()]})
        if path.startswith(f'{base}/build-orders/{BUILD}/package/files/'):
            name = path.split('/package/files/')[1]
            data = server.files[name]
            self.send_response(200)
            self.send_header('Content-Type', 'application/octet-stream')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data[:-1] if server.cut else data)
            return None
        if '/agent-fleet' in path:
            if server.fleet_refusal:
                return self._send(*server.fleet_refusal)
            return self._send(200, {'path': path, 'method': self.command, 'body': body})
        if path == f'{base}/generations':
            return self._send(201, {'id': 'g' * 32, 'state': 'succeeded'})
        if path == f"{base}/jobs/{'g' * 32}/result":
            return self._send(200, {'text': 'hello'})
        return self._send(200, {'path': self.path})

    do_GET = do_POST = do_DELETE = _handle


class Client:
    """Talks to the server the way an MCP client does: one JSON message per line."""

    def __init__(self, url, key=KEY):
        env = {name: value for name, value in os.environ.items() if not name.startswith('EDEN_')}
        env.update({'EDEN_BASE_URL': url, **({'EDEN_API_KEY': key} if key else {})})
        self.process = subprocess.Popen([sys.executable, str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        self.next = 0

    def send(self, method, params=None):
        self.next += 1
        self.process.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': self.next, 'method': method, 'params': params or {}}) + '\n')
        self.process.stdin.flush()
        return json.loads(self.process.stdout.readline())

    def tool(self, name, **arguments):
        return self.send('tools/call', {'name': name, 'arguments': arguments})['result']

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=10)
        self.process.stdout.close()
        self.process.stderr.close()


class Case(unittest.TestCase):
    def setUp(self):
        self.eden = Eden()
        threading.Thread(target=self.eden.serve_forever, daemon=True).start()
        self.url = f'http://127.0.0.1:{self.eden.server_port}'
        self.client = Client(self.url)
        self.addCleanup(self.client.close)
        self.addCleanup(self.eden.server_close)
        self.addCleanup(self.eden.shutdown)

    def sent(self, fragment):
        return [item for item in self.eden.seen if fragment in item[1]]

    def test_handshake_and_tools(self):
        reply = self.client.send('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 't', 'version': '1'}})['result']
        self.assertEqual(reply['protocolVersion'], '2025-06-18')
        self.assertEqual(reply['capabilities'], {'tools': {'listChanged': False}})
        self.assertEqual(self.client.send('initialize', {'protocolVersion': '1999-01-01'})['result']['protocolVersion'], '2025-06-18')
        self.assertEqual(self.client.send('ping')['result'], {})
        self.assertEqual(self.client.send('no/such')['error']['code'], -32601)
        tools = self.client.send('tools/list')['result']['tools']
        names = {tool['name'] for tool in tools}
        self.assertTrue({'start_build', 'check_build', 'answer_decision', 'read_trace', 'compare_checkpoints', 'test_model'} <= names)
        for tool in tools:
            self.assertEqual(tool['inputSchema']['type'], 'object')
            self.assertNotIn('key', [name for name in tool['inputSchema']['properties'] if name in ('api_key', 'key', 'token')])

    def test_a_notification_gets_no_reply_and_bad_lines_do_not_stop_it(self):
        self.client.process.stdin.write(json.dumps({'jsonrpc': '2.0', 'method': 'notifications/initialized'}) + '\nnot json\n')
        self.client.process.stdin.flush()
        self.assertEqual(json.loads(self.client.process.stdout.readline())['error']['code'], -32700)
        self.assertEqual(self.client.send('ping')['result'], {})

    def test_there_is_no_way_to_promote(self):
        tools = self.client.send('tools/list')['result']['tools']
        self.assertFalse([tool['name'] for tool in tools if 'promote' in tool['name'].lower()])
        decision = next(tool for tool in tools if tool['name'] == 'answer_decision')['inputSchema']['properties']['decision']
        self.assertNotIn('promote', decision['enum'])
        for name, arguments in (('promote', {'build': BUILD}), ('answer_decision', {'build': BUILD, 'decision': 'promote', 'choice': 'approve'}),
                                ('answer_decision', {'build': BUILD, 'decision': 'PROMOTE', 'choice': 'approve'})):
            self.assertTrue(self.client.tool(name, **arguments)['isError'])
        self.assertFalse(self.sent('/decisions'), 'the call never left the server')

    def test_a_build_is_marked_as_an_agents(self):
        reply = self.client.tool('start_build', prompt='Sort tickets', train_rows=10, settings={'steps': 2})
        self.assertFalse(reply['isError'])
        self.assertEqual(reply['structuredContent']['id'], BUILD)
        body = self.sent('/build-orders')[0][2]
        self.assertEqual(body['surface'], 'AGENT')
        self.assertEqual(body['approved_by'], 'test_agent')
        self.assertIs(body['pre_approved'], False)
        self.assertEqual(body['request'], {'prompt': 'Sort tickets', 'train_rows': 10, 'settings': {'steps': 2}})  # no terms_accepted unless chosen, so standing consent applies (2026-11-26)

    def test_an_answer_is_recorded_as_an_agents_never_a_persons(self):
        self.assertFalse(self.client.tool('answer_decision', build=BUILD, decision='approve_offer', choice='approve')['isError'])
        body = self.sent('/decisions')[0][2]
        self.assertEqual((body['station'], body['choice'], body['by']), ('approve_offer', 'approve', 'test_agent'))
        self.assertTrue(self.client.tool('answer_decision', build=BUILD, decision='approve_offer', choice='approve', by='person')['isError'])

    def test_each_read_tool_reaches_its_route(self):
        expected = {'list_builds': ({}, 'build-orders'), 'list_runs': ({'build': BUILD}, f'{BUILD}/runs'), 'list_steps': ({'build': BUILD, 'run': 'attempt-1.c'}, 'runs/attempt-1.c/steps'),
                    'list_tasks': ({'build': BUILD, 'run': 'attempt-1.c', 'step': 'eval-2'}, 'steps/eval-2/tasks'),
                    'read_trace': ({'build': BUILD, 'run': 'attempt-1.c', 'trace': 'eval-2.0'}, 'traces/eval-2.0'),
                    'compare_checkpoints': ({'build': BUILD, 'run': 'attempt-1.c', 'a': 'eval-2', 'b': 'eval-4'}, 'compare?a=eval-2&b=eval-4'),
                    'list_checkpoints': ({}, '/checkpoints'), 'list_models': ({}, '/api/catalog/models'), 'list_recipes': ({}, '/api/cookbook/recipes')}
        for name, (arguments, fragment) in expected.items():
            self.assertFalse(self.client.tool(name, **arguments)['isError'], name)
            self.assertTrue(self.sent(fragment), name)

    def test_wait_returns_state_and_events(self):
        document = self.client.tool('wait_for_build', build=BUILD, seconds=0)['structuredContent']
        self.assertIs(document['still_running'], False)
        self.assertEqual(document['next_cursor'], 5)
        self.assertEqual(document['build']['waiting_for'], 'approve_offer')

    def test_a_retry_keeps_the_same_request_key(self):
        self.client.tool('list_builds')
        self.eden.seen.clear()
        self.eden.fail_next = 2
        self.assertFalse(self.client.tool('test_model', prompt='hi')['isError'])
        keys = [item[2]['request_key'] for item in self.sent('/generations')]
        self.assertEqual(len(keys), 3)
        self.assertEqual(len(set(keys)), 1)

    def test_bad_input_gets_a_clear_error_and_never_repeats_values(self):
        for name, arguments, words in (('start_build', {}, 'Missing argument: prompt'), ('start_build', {'prompt': ''}, 'length'), ('start_build', {'prompt': 'x', 'token': 'hush-value'}, 'Unknown argument: token'),
                                       ('start_build', {'prompt': 'x', 'train_rows': 'hush-value'}, 'must be a integer'), ('start_build', {'prompt': 'x', 'train_rows': True}, 'must be a integer'),
                                       ('wait_for_build', {'build': BUILD, 'seconds': 500}, 'out of range')):
            reply = self.client.tool(name, **arguments)
            self.assertTrue(reply['isError'])
            self.assertIn(words, reply['content'][0]['text'])
            self.assertNotIn('hush-value', reply['content'][0]['text'])
        self.assertEqual(self.eden.seen, [])

    def test_the_key_never_appears_in_a_reply(self):
        replies = [self.client.tool('check_build', build=BUILD), self.client.tool('start_build', prompt='x'), self.client.send('tools/list')]
        self.assertTrue(all(item[3] == 'Bearer ' + KEY for item in self.eden.seen))
        self.assertNotIn(KEY, json.dumps(replies))

    def test_a_wrong_key_is_explained_and_a_missing_one_is_too(self):
        wrong = Client(self.url, key='edk_wrong')
        self.addCleanup(wrong.close)
        reply = wrong.tool('list_builds')
        self.assertTrue(reply['isError'])
        self.assertEqual(json.loads(reply['content'][0]['text'])['error'], 'invalid_api_key')
        self.assertNotIn('edk_wrong', reply['content'][0]['text'])
        missing = Client(self.url, key=None)
        self.addCleanup(missing.close)
        self.assertEqual(json.loads(missing.tool('list_builds')['content'][0]['text'])['error'], 'no_api_key')
        self.assertEqual(missing.send('ping')['result'], {})

    def test_plain_http_to_another_machine_is_refused(self):
        remote = Client('http://eden.example.com')
        self.addCleanup(remote.close)
        reply = remote.tool('list_builds')
        self.assertTrue(reply['isError'])
        self.assertIn('plain HTTP', reply['content'][0]['text'])

    def test_a_download_is_proved_against_its_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'package'
            document = self.client.tool('download_package', build=BUILD, folder=str(target))['structuredContent']
            self.assertEqual((document['sha256'], document['files']), (self.eden.sha, 2))
            self.assertEqual((target / 'nested' / 'config.json').read_bytes(), b'{}')

    def test_a_changed_or_cut_off_or_escaping_package_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            self.eden.sha = 'f' * 64
            reply = self.client.tool('download_package', build=BUILD, folder=str(Path(folder) / 'a'))
            self.assertEqual(json.loads(reply['content'][0]['text'])['error'], 'package_digest_mismatch')
            self.eden.sha, self.eden.cut = digest(FILES), True
            reply = self.client.tool('download_package', build=BUILD, folder=str(Path(folder) / 'b'))
            self.assertEqual(json.loads(reply['content'][0]['text'])['error'], 'download_cut_off')
            self.assertFalse(list((Path(folder) / 'b').rglob('*.partial')))
            self.eden.cut = False
            self.eden.files = {'../../escape.bin': b'x'}
            reply = self.client.tool('download_package', build=BUILD, folder=str(Path(folder) / 'c'))
            self.assertEqual(json.loads(reply['content'][0]['text'])['error'], 'bad_package')
            self.assertFalse((Path(folder).parent / 'escape.bin').exists())


class MoneyAnswers(Case):
    SHORT = {'error': 'insufficient_credit', 'message': 'You have $1.00. This run is estimated at $9.00.', 'balance_usd': 1.0, 'needed_usd': 9.0,
             'add_at_least_usd': 8.0, 'top_up_url': 'https://app.example/#/settings/billing?add=8.00', 'waits': True, 'next': ['top_up', 'wait_for_payment', 'cancel']}

    def error_of(self, reply):
        self.assertTrue(reply['isError'])
        return json.loads(reply['content'][0]['text'])

    def moves(self, **fields):
        self.eden.progress = {**self.eden.progress, **fields}
        status = self.client.tool('build_status', build=BUILD)['structuredContent']
        return {move['move']: move for move in status['legal_next']}

    def test_a_402_keeps_every_field(self):
        self.eden.fleet_refusal = (402, self.SHORT)
        error = self.error_of(self.client.tool('scale_agents_quote', target_agents=700))
        for key in ('add_at_least_usd', 'top_up_url', 'balance_usd', 'needed_usd', 'waits', 'next'):
            self.assertEqual(error[key], self.SHORT[key], key)
        self.assertEqual((error['error'], error['status']), ('insufficient_credit', 402))

    def test_a_403_keeps_the_approval_link_and_cap(self):
        refusal = {'error': 'agent_spend_needs_person', 'message': 'Over the cap.', 'cap_usd': 5.0, 'offer_usd': 9.0, 'approval_link': 'https://app.example/#/builds/x', 'next': ['ask_the_person']}
        self.eden.fleet_refusal = (403, refusal)
        error = self.error_of(self.client.tool('scale_agents_apply', quote='a' * 32))
        for key in ('cap_usd', 'offer_usd', 'approval_link', 'next'):
            self.assertEqual(error[key], refusal[key], key)
        self.assertEqual(error['status'], 403)

    def test_an_error_without_extra_fields_is_as_before(self):
        self.eden.fleet_refusal = (400, {'error': 'bad_thing', 'message': 'No.', 'field': 'x'})
        error = self.error_of(self.client.tool('get_agent_fleet'))
        self.assertEqual((error['error'], error['message'], error['field']), ('bad_thing', 'No.', 'x'))

    def test_over_the_cap_the_approval_is_a_persons(self):
        moves = self.moves(agent_may_approve=False, agent_cap_usd=5.0, agent_approval_why='Over your cap of $5.00.', offer_usd=9.0)
        self.assertEqual(moves['approve_offer']['who'], 'person')
        self.assertIn('approval_link', moves['approve_offer'])
        self.assertEqual((moves['approve_offer']['why'], moves['approve_offer']['agent_cap_usd']), ('Over your cap of $5.00.', 5.0))
        self.assertNotIn('answer_decision', moves)

    def test_under_the_cap_the_agent_may_approve_without_asking_first(self):
        moves = self.moves(agent_may_approve=True, agent_cap_usd=20.0, agent_approval_why='Under your cap.', offer_usd=9.0)
        self.assertEqual(moves['answer_decision']['who'], 'agent')
        self.assertNotIn('ask_the_person_first', moves['answer_decision'])
        self.assertEqual(moves['answer_decision']['agent_cap_usd'], 20.0)

    def test_without_cap_data_the_agent_still_asks_first(self):
        moves = self.moves()
        self.assertIs(moves['answer_decision']['ask_the_person_first'], True)

    def test_short_credit_adds_a_person_move_top_up_and_says_it_waits(self):
        moves = self.moves(agent_may_approve=True, agent_cap_usd=20.0, agent_approval_why='ok', offer_usd=9.0, insufficient_credit=self.SHORT)
        top = moves['top_up']
        self.assertEqual((top['who'], top['top_up_url'], top['waits'], top['add_at_least_usd']), ('person', self.SHORT['top_up_url'], True, 8.0))

    def test_no_top_up_move_when_credit_is_enough(self):
        self.assertNotIn('top_up', self.moves(agent_may_approve=True, insufficient_credit=None))

    def test_fleet_tools_reach_their_routes(self):
        base = f'/api/projects/{PROJECT}/agent-fleet'
        self.client.tool('get_agent_fleet')
        self.client.tool('scale_agents_quote', target_agents=700)
        self.client.tool('scale_agents_apply', quote='a' * 32)
        seen = [(method, path, body) for method, path, body, _ in self.eden.seen if '/agent-fleet' in path]
        self.assertEqual(seen, [('GET', base, None), ('POST', base + '/quote', {'target_agents': 700}), ('POST', base + '/apply', {'quote': 'a' * 32})])

    def test_fleet_tools_refuse_bad_input_before_sending(self):
        for name, arguments in (('scale_agents_quote', {'target_agents': -1}), ('scale_agents_quote', {'target_agents': 5001}), ('scale_agents_quote', {'target_agents': '7'}),
                                ('scale_agents_quote', {}), ('scale_agents_apply', {'quote': 'nope'}), ('scale_agents_apply', {})):
            self.assertTrue(self.client.tool(name, **arguments)['isError'], (name, arguments))
        self.assertFalse(self.sent('/agent-fleet'))


class Skill(unittest.TestCase):
    def test_the_skill_names_only_tools_that_exist(self):
        import re
        sys.path.insert(0, str(SERVER.parent))
        from eden_mcp import TOOLS
        text = (ROOT / 'plugins/eden/skills/eden/SKILL.md').read_text()
        self.assertRegex(text, r'\A---\nname: eden\ndescription: .+\n---\n')
        words = set(re.findall(r'`([a-z]+_[a-z_]+)`', text)) - {'accept_terms', 'still_running', 'next_cursor', 'waiting_for', 'approve_offer', 'retrain_or_deploy', 'no_api_key', 'request_key', 'legal_next', 'top_up'}
        self.assertTrue(words)
        self.assertEqual(words - set(TOOLS), set())
        self.assertIn('Only a person can promote', text)


class Boundary(unittest.TestCase):
    """This repo holds client code only, and talks to Eden over its API."""

    def test_no_factory_code_recipes_catalogs_or_secrets(self):
        tracked = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split('\n')
        allowed = ('.agents/', '.claude-plugin/', '.grok-plugin/', 'plugins/eden/', 'docs/', 'tests/', 'README.md', 'LICENSE', 'package.json', '.gitignore',
                   # the Gemini CLI extension and the Antigravity plugin sit at the repo root, where those hosts look for them
                   '.antigravity-plugin/', 'assets/', 'commands/', 'rules/', 'skills/', 'GEMINI.md', 'gemini-extension.json', 'mcp_config.json')
        for name in filter(None, tracked):
            self.assertTrue(name.startswith(allowed), name)
            text = (ROOT / name).read_text(errors='replace')
            if name.startswith('tests/'):
                continue
            self.assertNotRegex(text, r'\b(?:edk_[A-Za-z0-9_-]{40,}|sk-[A-Za-z0-9_-]{24,}|hf_[A-Za-z0-9]{25,})\b', name)
            self.assertNotRegex(text, r'(?m)^\s*(?:from|import)\s+(?:services|packages|eden_sdk)\b', name)


if __name__ == '__main__':
    unittest.main()

