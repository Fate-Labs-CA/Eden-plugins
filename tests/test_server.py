"""The real server process over real stdio, against a small stand-in for Eden's REST API. Standard library only.

The stand-in proves what the client sends. The main Eden repo runs this same server against the real factory.
"""
import hashlib
import http.server
import json
import os
from pathlib import Path
import re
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
        self.fleet_monitor_refusal = None
        self.agent_policy = {
            'project_id': PROJECT,
            'spend_cap_per_build_usd': 50.0,
            'spend_cap_monthly_usd': 250.0,
            'agent_can_promote': False,
            'month': '2026-11',
            'monthly_spent_usd': 0.0,
            'monthly_remaining_usd': 250.0,
            'agents_may_change': False,
        }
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
                if not server.agent_policy.get('agent_can_promote'):
                    return self._send(403, {
                        'error': 'agent_promote_disabled',
                        'message': 'Agent promote is disabled for this project. An owner or admin can enable agent_can_promote in Project Settings or promote manually in the Eden app.',
                        'next': ['enable_agent_promote_in_project_settings', 'promote_in_the_app'],
                    })
                return self._send(201, {'order': {'id': BUILD}, 'job': {'id': 'j' * 32}})
            return self._send(201, {'order': {'id': BUILD}, 'job': {'id': 'j' * 32}})
        if path == f'{base}/build-orders/{BUILD}/shelf' and self.command == 'POST':
            return self._send(200, {'order_id': BUILD, 'state': body['to']})
        if path == f'{base}/build-orders/shelf-failed' and self.command == 'POST':
            return self._send(200, {'deleted': [BUILD], 'count': 1})
        if path == f'{base}/build-orders/{BUILD}/warm' and self.command == 'POST':
            return self._send(200, {'order_id': BUILD, 'move': body['move'], 'minutes': body.get('minutes')})
        if path == f'{base}/build-orders/{BUILD}/messages' and self.command == 'POST':
            return self._send(200, {'reply': 'acknowledged', 'text': body['text']})
        if path == f'{base}/build-orders/{BUILD}/sources' and self.command == 'POST':
            return self._send(201, {'source': body})
        if path == f'{base}/agent-policy' and self.command == 'GET':
            return self._send(200, server.agent_policy)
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
        match_fleet_status = re.fullmatch(r'/api/projects/([^/]+)/fleet/status', path)
        if match_fleet_status and self.command == 'GET':
            if server.fleet_monitor_refusal:
                return self._send(*server.fleet_monitor_refusal)
            proj = match_fleet_status.group(1)
            return self._send(200, {
                'project_id': proj,
                'status': 'healthy',
                'summary': '1 deployed model healthy; 1 active build healthy.',
                'models': [{'deployment_id': 'dep-support-v1', 'status': 'healthy', 'requests_per_minute': 120.0, 'tokens_per_second': 120.0, 'p50_ms': 190.0, 'p95_ms': 280.0, 'capacity_utilization_pct': 12.0, 'error_rate_5xx': 0.0, 'error_rate_4xx': 0.0}],
                'builds': [{'order_id': BUILD, 'status': 'healthy', 'heartbeat_age_s': 4.0}],
                'alerts': [],
            })
        match_model_tel = re.fullmatch(r'/api/projects/([^/]+)/fleet/models/([^/]+)/telemetry', path)
        if match_model_tel and self.command == 'GET':
            if server.fleet_monitor_refusal:
                return self._send(*server.fleet_monitor_refusal)
            proj, dep = match_model_tel.group(1), match_model_tel.group(2)
            return self._send(200, {
                'project_id': proj,
                'deployment_id': dep,
                'status': 'near_capacity',
                'recommended_action': 'scale_up',
                'requests_per_minute': 4700.0,
                'tokens_per_second': 3133.3,
                'p50_ms': 220.0,
                'p95_ms': 410.0,
                'capacity_utilization_pct': 94.0,
                'error_rate_5xx': 0.0,
                'error_rate_4xx': 0.0,
                'queue_depth': 18,
                'alerts': [{'code': 'near_capacity', 'severity': 'warning', 'message': 'Model is at 94.0% capacity.'}],
            })
        match_build_health = re.fullmatch(r'/api/projects/([^/]+)/fleet/builds/([^/]+)/health', path)
        if match_build_health and self.command == 'GET':
            if server.fleet_monitor_refusal:
                return self._send(*server.fleet_monitor_refusal)
            proj, order = match_build_health.group(1), match_build_health.group(2)
            return self._send(200, {
                'project_id': proj,
                'order_id': order,
                'status': 'stale_heartbeat',
                'heartbeat_age_s': 185.0,
                'watchdog_killed': False,
                'crashed': False,
                'alerts': [{'code': 'stale_heartbeat', 'severity': 'warning', 'message': 'No heartbeat for 185s.'}],
            })
        if path == f'{base}/generations':
            return self._send(201, {'id': 'g' * 32, 'state': 'succeeded'})
        if path == f"{base}/jobs/{'g' * 32}/result":
            return self._send(200, {'text': 'hello'})
        return self._send(200, {'path': self.path})

    do_GET = do_POST = do_DELETE = _handle


class Client:
    """Talks to the server the way an MCP client does: one JSON message per line."""

    def __init__(self, url, key=KEY, *, config_file=None, extra_env=None):
        env = {name: value for name, value in os.environ.items() if not name.startswith('EDEN_')}
        # Isolate tests from any real ~/.eden/config.json on the developer's machine unless explicitly passed.
        env['EDEN_CONFIG_FILE'] = str(config_file) if config_file is not None else '/nonexistent/eden-test-config.json'
        if url is not None:
            env['EDEN_BASE_URL'] = url
        if key is not None:
            env['EDEN_API_KEY'] = key
        if extra_env:
            env.update(extra_env)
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

    def test_promote_model_respects_server_policy_and_never_fakes_success(self):
        tools = self.client.send('tools/list')['result']['tools']
        names = {tool['name'] for tool in tools}
        self.assertIn('promote_model', names)
        decision = next(tool for tool in tools if tool['name'] == 'answer_decision')['inputSchema']['properties']['decision']
        self.assertNotIn('promote', decision['enum'])
        # answer_decision still refuses promote before sending
        for arguments in ({'build': BUILD, 'decision': 'promote', 'choice': 'approve'},
                          {'build': BUILD, 'decision': 'PROMOTE', 'choice': 'approve'}):
            self.assertTrue(self.client.tool('answer_decision', **arguments)['isError'])
        self.assertFalse(self.sent('/decisions'), 'answer_decision promote never left the server')

        # When agent_can_promote is disabled (default), server refuses with 403 agent_promote_disabled
        refused = self.client.tool('promote_model', build=BUILD)
        self.assertTrue(refused['isError'])
        err = json.loads(refused['content'][0]['text'])
        self.assertEqual(err['error'], 'agent_promote_disabled')
        self.assertEqual(err['status'], 403)
        body = self.sent('/decisions')[-1][2]
        self.assertEqual((body['station'], body['choice'], body['by']), ('promote', 'approve', 'test_agent'))

        # When agent_can_promote is enabled on the project, promote_model succeeds
        self.eden.agent_policy['agent_can_promote'] = True
        ok = self.client.tool('promote_model', build=BUILD)
        self.assertFalse(ok['isError'])
        self.assertEqual(ok['structuredContent']['id'], BUILD)

    def test_default_url_and_version_and_config_file_fallback(self):
        sys.path.insert(0, str(SERVER.parent))
        import importlib
        import eden_mcp
        importlib.reload(eden_mcp)
        self.assertEqual(eden_mcp.DEFAULT_URL, 'https://eden.fatelabs.ca')
        self.assertEqual(eden_mcp.SERVER_INFO['version'], '0.3.0')

        with tempfile.TemporaryDirectory() as folder:
            cfg = Path(folder) / 'config.json'
            # 1. Reads lowercase api_key and base_url when env vars are unset
            cfg.write_text(json.dumps({'api_key': KEY, 'base_url': self.url}))
            client = Client(None, key=None, config_file=cfg)
            self.addCleanup(client.close)
            reply = client.tool('list_builds')
            self.assertFalse(reply['isError'], reply)
            self.assertNotIn(KEY, json.dumps(reply))

            # 2. Reads uppercase EDEN_API_KEY and EDEN_BASE_URL keys too
            cfg_upper = Path(folder) / 'upper.json'
            cfg_upper.write_text(json.dumps({'EDEN_API_KEY': KEY, 'EDEN_BASE_URL': self.url}))
            client_upper = Client(None, key=None, config_file=cfg_upper)
            self.addCleanup(client_upper.close)
            self.assertFalse(client_upper.tool('list_builds')['isError'])

            # 3. Unexpanded placeholder env vars fall back to config file cleanly
            client_placeholder = Client('${EDEN_BASE_URL}', key='${EDEN_API_KEY}', config_file=cfg)
            self.addCleanup(client_placeholder.close)
            self.assertFalse(client_placeholder.tool('list_builds')['isError'])

            # 4. Env vars ALWAYS win over config file
            cfg_wrong = Path(folder) / 'wrong.json'
            cfg_wrong.write_text(json.dumps({'api_key': 'edk_wrong_from_file', 'base_url': 'http://127.0.0.1:1'}))
            client_env_wins = Client(self.url, key=KEY, config_file=cfg_wrong)
            self.addCleanup(client_env_wins.close)
            self.assertFalse(client_env_wins.tool('list_builds')['isError'])

            # 5. Corrupt/invalid JSON config file is ignored cleanly
            cfg_bad = Path(folder) / 'bad.json'
            cfg_bad.write_text('{not json')
            client_bad = Client(self.url, key=None, config_file=cfg_bad)
            self.addCleanup(client_bad.close)
            err = json.loads(client_bad.tool('list_builds')['content'][0]['text'])
            self.assertEqual(err['error'], 'no_api_key')

            # 6. Default ~/.eden/config.json path is read when HOME is set and EDEN_CONFIG_FILE is absent
            eden_dir = Path(folder) / '.eden'
            eden_dir.mkdir()
            (eden_dir / 'config.json').write_text(json.dumps({'api_key': KEY, 'base_url': self.url}))
            env_home = {name: value for name, value in os.environ.items() if not name.startswith('EDEN_')}
            env_home['HOME'] = folder
            proc = subprocess.Popen([sys.executable, str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env_home)
            try:
                proc.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'list_builds', 'arguments': {}}}) + '\n')
                proc.stdin.flush()
                res = json.loads(proc.stdout.readline())['result']
                self.assertFalse(res['isError'], res)
            finally:
                proc.stdin.close()
                proc.wait(timeout=10)
                proc.stdout.close()
                proc.stderr.close()

    def test_full_control_build_tools_and_decision_options(self):
        base = f'/api/projects/{PROJECT}'

        # delete_build / archive_build / restore_build
        for tool_name, expected_to in (('delete_build', 'deleted'), ('archive_build', 'archived'), ('restore_build', 'listed')):
            reply = self.client.tool(tool_name, build=BUILD)
            self.assertFalse(reply['isError'], tool_name)
            self.assertEqual(reply['structuredContent']['state'], expected_to)
            method, path, body, _ = self.sent('/shelf')[-1]
            self.assertEqual((method, path, body), ('POST', f'{base}/build-orders/{BUILD}/shelf', {'to': expected_to}))

        # delete_failed_builds
        reply = self.client.tool('delete_failed_builds')
        self.assertFalse(reply['isError'])
        self.assertEqual(reply['structuredContent']['count'], 1)
        method, path, body, _ = self.sent('/shelf-failed')[-1]
        self.assertEqual((method, path, body), ('POST', f'{base}/build-orders/shelf-failed', {}))

        # warm_build
        reply = self.client.tool('warm_build', build=BUILD, move='warm', minutes=15)
        self.assertFalse(reply['isError'])
        method, path, body, _ = self.sent('/warm')[-1]
        self.assertEqual((method, path, body), ('POST', f'{base}/build-orders/{BUILD}/warm', {'move': 'warm', 'minutes': 15}))
        reply_stop = self.client.tool('warm_build', build=BUILD, move='stop')
        self.assertFalse(reply_stop['isError'])
        self.assertEqual(self.sent('/warm')[-1][2], {'move': 'stop'})
        self.assertTrue(self.client.tool('warm_build', build=BUILD, move='nope')['isError'])
        self.assertTrue(self.client.tool('warm_build', build=BUILD, move='extend', minutes=61)['isError'])

        # send_build_message
        reply = self.client.tool('send_build_message', build=BUILD, text='Why did loss spike?')
        self.assertFalse(reply['isError'])
        method, path, body, _ = self.sent('/messages')[-1]
        self.assertEqual((method, path, body), ('POST', f'{base}/build-orders/{BUILD}/messages', {'text': 'Why did loss spike?'}))
        self.assertTrue(self.client.tool('send_build_message', build=BUILD, text='')['isError'])

        # attach_source
        reply = self.client.tool('attach_source', build=BUILD, kind='public', dataset_id='asappresearch/abcd')
        self.assertFalse(reply['isError'], reply)
        method, path, body, _ = self.sent('/sources')[-1]
        self.assertEqual((method, path), ('POST', f'{base}/build-orders/{BUILD}/sources'))
        self.assertEqual(body['kind'], 'public')
        self.assertEqual(body['dataset_id'], 'asappresearch/abcd')
        self.assertIn('request_key', body)
        # mismatched ref field refused before sending
        before = len(self.sent('/sources'))
        self.assertTrue(self.client.tool('attach_source', build=BUILD, kind='public', upload_id='a' * 32)['isError'])
        self.assertTrue(self.client.tool('attach_source', build=BUILD, kind='repo')['isError'])
        self.assertEqual(len(self.sent('/sources')), before)

        # get_agent_policy
        reply = self.client.tool('get_agent_policy')
        self.assertFalse(reply['isError'])
        self.assertEqual(reply['structuredContent']['spend_cap_per_build_usd'], 50.0)
        self.assertIs(reply['structuredContent']['agent_can_promote'], False)
        self.assertEqual(self.sent('/agent-policy')[-1][:2], ('GET', f'{base}/agent-policy'))

        # answer_decision with spend_limit_usd (#548) and feasibility_acknowledged (#547)
        reply = self.client.tool('answer_decision', build=BUILD, decision='approve_offer', choice='approve',
                                 spend_limit_usd=25.5, feasibility_acknowledged=True)
        self.assertFalse(reply['isError'], reply)
        body = self.sent('/decisions')[-1][2]
        self.assertEqual(body['spend_limit_usd'], 25.5)
        self.assertIs(body['feasibility_acknowledged'], True)
        # invalid spend_limit_usd refused before sending
        before = len(self.sent('/decisions'))
        self.assertTrue(self.client.tool('answer_decision', build=BUILD, decision='approve_offer', choice='approve', spend_limit_usd=0)['isError'])
        self.assertTrue(self.client.tool('answer_decision', build=BUILD, decision='approve_offer', choice='approve', spend_limit_usd=-5)['isError'])
        self.assertEqual(len(self.sent('/decisions')), before)

    def test_a_build_is_marked_as_an_agents(self):
        reply = self.client.tool('start_build', prompt='Sort tickets', train_rows=10, settings={'steps': 2})
        self.assertFalse(reply['isError'])
        self.assertEqual(reply['structuredContent']['id'], BUILD)
        body = self.sent('/build-orders')[0][2]
        self.assertEqual(body['surface'], 'AGENT')
        self.assertEqual(body['approved_by'], 'test_agent')
        self.assertIs(body['pre_approved'], False)
        self.assertEqual(body['request'], {'prompt': 'Sort tickets', 'terms_accepted': False, 'train_rows': 10, 'settings': {'steps': 2}})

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

    def test_promote_legal_next_follows_requires_person(self):
        # When project has agent_can_promote enabled, Eden sets requires_person=False -> agent may call promote_model
        moves_agent = self.moves(waiting_for='promote', requires_person=False)
        self.assertIn('promote_model', moves_agent)
        self.assertEqual(moves_agent['promote_model']['who'], 'agent')
        self.assertNotIn('promote', moves_agent)

        # When requires_person is True (or omitted), promote stays a person's move with approval_link
        moves_person = self.moves(waiting_for='promote', requires_person=True)
        self.assertIn('promote', moves_person)
        self.assertEqual(moves_person['promote']['who'], 'person')
        self.assertIn('approval_link', moves_person['promote'])
        self.assertNotIn('promote_model', moves_person)

        self.eden.progress = {'id': BUILD, 'state': 'waiting', 'active_job': None, 'waiting_for': 'promote'}
        status = self.client.tool('build_status', build=BUILD)['structuredContent']
        moves_default = {move['move']: move for move in status['legal_next']}
        self.assertEqual(moves_default['promote']['who'], 'person')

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


class FleetTelemetry(unittest.TestCase):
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

    def test_fleet_telemetry_tool_schemas(self):
        tools = {tool['name']: tool for tool in self.client.send('tools/list')['result']['tools']}
        for name in ('fleet_status', 'model_telemetry', 'build_health'):
            self.assertIn(name, tools)
            schema = tools[name]['inputSchema']
            self.assertEqual(schema['type'], 'object')
            self.assertIs(schema['additionalProperties'], False)
            self.assertIn('project_id', schema['properties'])
            self.assertNotIn('project_id', schema['required'])
            self.assertNotIn('\u2014', tools[name]['description'])

        self.assertEqual(tools['fleet_status']['inputSchema']['required'], [])
        self.assertEqual(tools['model_telemetry']['inputSchema']['required'], ['deployment_id'])
        self.assertEqual(tools['build_health']['inputSchema']['required'], ['order_id'])

    def test_fleet_telemetry_tools_reach_default_and_explicit_project_routes(self):
        other_project = 'a' * 32

        # 1. fleet_status (default project from /api/me, then explicit project_id)
        reply = self.client.tool('fleet_status')
        self.assertFalse(reply['isError'], reply)
        doc = reply['structuredContent']
        self.assertEqual(doc['project_id'], PROJECT)
        self.assertEqual(doc['status'], 'healthy')
        self.assertIn('1 deployed model healthy', doc['summary'])
        self.assertEqual(json.loads(reply['content'][0]['text']), doc)
        self.assertEqual(self.sent('/fleet/status')[-1][:2], ('GET', f'/api/projects/{PROJECT}/fleet/status'))

        reply_explicit = self.client.tool('fleet_status', project_id=other_project)
        self.assertFalse(reply_explicit['isError'], reply_explicit)
        self.assertEqual(reply_explicit['structuredContent']['project_id'], other_project)
        self.assertEqual(self.sent('/fleet/status')[-1][:2], ('GET', f'/api/projects/{other_project}/fleet/status'))

        # 2. model_telemetry (default project, then explicit project_id)
        tel = self.client.tool('model_telemetry', deployment_id='dep-support-v1')
        self.assertFalse(tel['isError'], tel)
        tel_doc = tel['structuredContent']
        self.assertEqual(tel_doc['project_id'], PROJECT)
        self.assertEqual(tel_doc['deployment_id'], 'dep-support-v1')
        self.assertEqual(tel_doc['requests_per_minute'], 4700.0)
        self.assertEqual(tel_doc['capacity_utilization_pct'], 94.0)
        self.assertEqual(tel_doc['status'], 'near_capacity')
        self.assertEqual(json.loads(tel['content'][0]['text']), tel_doc)
        self.assertEqual(
            self.sent('/telemetry')[-1][:2],
            ('GET', f'/api/projects/{PROJECT}/fleet/models/dep-support-v1/telemetry'),
        )

        tel_explicit = self.client.tool('model_telemetry', deployment_id='dep.v2:canary', project_id=other_project)
        self.assertFalse(tel_explicit['isError'], tel_explicit)
        self.assertEqual(tel_explicit['structuredContent']['project_id'], other_project)
        self.assertEqual(
            self.sent('/telemetry')[-1][:2],
            ('GET', f'/api/projects/{other_project}/fleet/models/dep.v2%3Acanary/telemetry'),
        )

        # 3. build_health (default project, then explicit project_id)
        health = self.client.tool('build_health', order_id=BUILD)
        self.assertFalse(health['isError'], health)
        health_doc = health['structuredContent']
        self.assertEqual(health_doc['project_id'], PROJECT)
        self.assertEqual(health_doc['order_id'], BUILD)
        self.assertEqual(health_doc['status'], 'stale_heartbeat')
        self.assertEqual(json.loads(health['content'][0]['text']), health_doc)
        self.assertEqual(
            self.sent('/health')[-1][:2],
            ('GET', f'/api/projects/{PROJECT}/fleet/builds/{BUILD}/health'),
        )

        health_explicit = self.client.tool('build_health', order_id=BUILD, project_id=other_project)
        self.assertFalse(health_explicit['isError'], health_explicit)
        self.assertEqual(health_explicit['structuredContent']['project_id'], other_project)
        self.assertEqual(
            self.sent('/health')[-1][:2],
            ('GET', f'/api/projects/{other_project}/fleet/builds/{BUILD}/health'),
        )

    def test_fleet_telemetry_http_errors_preserve_error_code_and_status(self):
        for tool_name, args, err_code, message in (
            ('fleet_status', {'project_id': 'c' * 32}, 'project_not_found', 'Project not found.'),
            ('model_telemetry', {'deployment_id': 'dep-missing'}, 'deployment_not_found', 'No deployed model with that ID in this project.'),
            ('build_health', {'order_id': BUILD}, 'build_order_not_found', 'Build order not found.'),
        ):
            self.eden.fleet_monitor_refusal = (404, {'error': err_code, 'message': message})
            reply = self.client.tool(tool_name, **args)
            self.assertTrue(reply['isError'], (tool_name, reply))
            err = json.loads(reply['content'][0]['text'])
            self.assertEqual((err['error'], err['message'], err['status']), (err_code, message, 404))

    def test_fleet_telemetry_bad_input_refused_before_sending(self):
        bad_calls = (
            ('fleet_status', {'project_id': '../other'}),
            ('fleet_status', {'project_id': 'not-hex'}),
            ('fleet_status', {'extra': 1}),
            ('model_telemetry', {}),
            ('model_telemetry', {'deployment_id': ''}),
            ('model_telemetry', {'deployment_id': '../escape'}),
            ('model_telemetry', {'deployment_id': 'has space'}),
            ('model_telemetry', {'deployment_id': 'dep-1', 'project_id': 'bad'}),
            ('build_health', {}),
            ('build_health', {'order_id': 'not-hex'}),
            ('build_health', {'order_id': BUILD, 'project_id': 'bad'}),
        )
        for name, arguments in bad_calls:
            reply = self.client.tool(name, **arguments)
            self.assertTrue(reply['isError'], (name, arguments))
            self.assertNotIn('There is no tool with that name', reply['content'][0]['text'])
        self.assertFalse(self.sent('/fleet/'))


class Skill(unittest.TestCase):
    def test_the_skill_names_only_tools_that_exist(self):
        import re
        sys.path.insert(0, str(SERVER.parent))
        from eden_mcp import TOOLS
        text = (ROOT / 'plugins/eden/skills/eden/SKILL.md').read_text()
        self.assertRegex(text, r'\A---\nname: eden\ndescription: .+\n---\n')
        words = set(re.findall(r'`([a-z]+_[a-z_]+)`', text)) - {
            'accept_terms', 'still_running', 'next_cursor', 'waiting_for', 'approve_offer', 'retrain_or_deploy',
            'no_api_key', 'request_key', 'legal_next', 'top_up', 'agent_can_promote', 'spend_limit_usd',
            'feasibility_acknowledged', 'api_key', 'base_url', 'agent_promote_disabled', 'answer_questions',
            'requires_person', 'intake_upload', 'trace_batch', 'upload_id', 'trace_batch_id', 'repository_id', 'dataset_id',
        }
        self.assertTrue(words)
        self.assertEqual(words - set(TOOLS), set())
        self.assertIn('agent_can_promote', text)
        self.assertIn('promote_model', text)
        self.assertIn('~/.eden/config.json', text)
        for tool_name in ('fleet_status', 'model_telemetry', 'build_health'):
            self.assertIn(tool_name, text)
        self.assertNotIn('\u2014', text)
        self.assertNotIn('\u2014', (ROOT / 'instructions.md').read_text())


class Boundary(unittest.TestCase):
    """This repo holds client code only, and talks to Eden over its API."""

    def test_no_factory_code_recipes_catalogs_or_secrets(self):
        tracked = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split('\n')
        allowed = ('.agents/', '.claude-plugin/', '.cursor-plugin/', '.grok-plugin/', 'plugins/', 'docs/', 'scripts/', 'tests/',
                   'README.md', 'package.json', 'gemini-extension.json', 'kimi.plugin.json', 'instructions.md', '.gitignore')
        for name in filter(None, tracked):
            self.assertTrue(name.startswith(allowed), name)
            text = (ROOT / name).read_text(errors='replace')
            if name.startswith('tests/'):
                continue
            self.assertNotRegex(text, r'\b(?:edk_[A-Za-z0-9_-]{40,}|sk-[A-Za-z0-9_-]{24,}|hf_[A-Za-z0-9]{25,})\b', name)
            self.assertNotRegex(text, r'(?m)^\s*(?:from|import)\s+(?:services|packages|eden_sdk)\b', name)


if __name__ == '__main__':
    unittest.main()
