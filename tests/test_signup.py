"""sign_up and log_in: the device-authorization flow against a stand-in for Eden's two public routes. Standard library only.

The stand-in proves what the client sends and what it does with each answer. The main Eden repo runs the real routes.
"""
import http.server
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / 'plugins' / 'eden' / 'server' / 'eden_mcp.py'
sys.path.insert(0, str(SERVER.parent))
import eden_mcp  # noqa: E402

KEY = 'edk_' + 'Zq9' * 14
DEVICE = 'device-secret-' + 'd' * 40
PROJECT = 'a1' * 16
STARTED = {'device_code': DEVICE, 'user_code': 'BCDF-GHJK', 'verification_uri': 'https://eden.fatelabs.ca/agent-signup',
           'verification_uri_complete': 'https://eden.fatelabs.ca/agent-signup?code=BCDF-GHJK', 'expires_in': 600, 'interval': 1,
           'state': 'pending', 'meaning': 'Waiting for the person.', 'legal_next': []}
PENDING = (400, {'error': 'authorization_pending', 'interval': 1})
SLOW = (400, {'error': 'slow_down', 'interval': 2})
SUCCESS = (200, {'api_key': KEY, 'key': {'id': 7, 'prefix': KEY[:12], 'scope': 'full'}, 'project_id': PROJECT, 'organization_id': 'o1', 'scope': 'full', 'state': 'claimed'})


class Eden(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(('127.0.0.1', 0), Handler)
        self.seen, self.tokens, self.start = [], [], (200, STARTED)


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
        self.server.seen.append((self.command, self.path, body, self.headers.get('Authorization'), self.headers.get('Content-Type')))
        if self.path == '/api/agent-signup/start':
            return self._send(*self.server.start)
        if self.path == '/api/agent-signup/token':
            return self._send(*(self.server.tokens.pop(0) if self.server.tokens else PENDING))
        if self.headers.get('Authorization') != 'Bearer ' + KEY:
            return self._send(401, {'error': 'invalid_api_key', 'message': 'That API key is not valid.'})
        if self.path == '/api/me':
            return self._send(200, {'project_id': PROJECT})
        return self._send(200, {'builds': []})

    do_GET = do_POST = _handle


class Client:
    """The real server over real stdio, with its own throwaway home so nothing touches the person's setup."""

    def __init__(self, url, home, name='gemini-cli', extra=None):
        env = {name_: value for name_, value in os.environ.items() if not name_.startswith('EDEN_')}
        env.update({'EDEN_BASE_URL': url, 'HOME': home, 'EDEN_KEYCHAIN': 'off', **(extra or {})})
        self.process = subprocess.Popen([sys.executable, str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        self.next = 0
        self.send('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': name, 'version': '1'}})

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


def text(reply):
    return json.dumps(reply)


def untracked():
    return subprocess.run(['git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, check=True).stdout


class Case(unittest.TestCase):
    def setUp(self):
        self.eden = Eden()
        threading.Thread(target=self.eden.serve_forever, daemon=True).start()
        self.url = f'http://127.0.0.1:{self.eden.server_port}'
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.addCleanup(self.eden.server_close)
        self.addCleanup(self.eden.shutdown)

    def client(self, **kwargs):
        client = Client(self.url, self.home.name, **kwargs)
        self.addCleanup(client.close)
        return client

    def sent(self, fragment):
        return [item for item in self.eden.seen if fragment in item[1]]


class EndToEnd(Case):
    def test_sign_up_then_wait_stores_the_key_and_the_next_call_uses_it(self):
        before = untracked()
        client = self.client()
        first = client.tool('sign_up')
        self.assertFalse(first['isError'])
        document = first['structuredContent']
        self.assertEqual(document['state'], 'pending')
        self.assertIn('https://eden.fatelabs.ca/agent-signup?code=BCDF-GHJK', document['message'])
        self.assertIn('BCDF-GHJK', document['message'])
        self.assertIn('Allow', document['message'])
        start = self.sent('/start')
        self.assertEqual(len(start), 1)
        self.assertEqual(start[0][2], {'client': 'gemini-cli', 'mode': 'sign_up'})  # detected from the host's own name
        self.assertEqual((start[0][3], start[0][4]), (None, 'application/json'))  # public: no key, JSON body
        self.assertEqual(self.sent('/token'), [])  # the first call never waits

        self.eden.tokens[:] = [PENDING, SLOW, SUCCESS]
        done = client.tool('sign_up', wait=True)
        self.assertFalse(done['isError'])
        self.assertEqual(done['structuredContent']['state'], 'claimed')
        self.assertEqual(done['structuredContent']['key_prefix'], KEY[:12])
        self.assertEqual(done['structuredContent']['project_id'], PROJECT)
        self.assertEqual(len(self.sent('/start')), 1)
        self.assertEqual([item[2] for item in self.sent('/token')], [{'device_code': DEVICE}] * 3)
        self.assertTrue(all(item[3] is None for item in self.sent('/token')))

        # Before any key arrived, no tool could send one; now the very next call carries it, with no restart.
        listed = client.tool('list_builds')
        self.assertFalse(listed['isError'])
        self.assertEqual(self.sent('/build-orders')[-1][1], f'/api/projects/{PROJECT}/build-orders')  # the project came with the key
        self.assertEqual(self.sent('/build-orders')[-1][3], 'Bearer ' + KEY)

        everything = text([first, done, listed])
        self.assertNotIn(KEY, everything)
        self.assertNotIn(KEY[12:], everything)
        self.assertNotIn(DEVICE, everything)

        # Saved the way a headless host keeps it: the owner-only file the eden CLI reads.
        saved = Path(self.home.name) / '.config' / 'eden' / 'credentials.json'
        self.assertEqual(json.loads(saved.read_text()), {'base_url': self.url, 'api_key': KEY, 'project': PROJECT})
        self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
        self.assertEqual(done['structuredContent']['stored'], 'file')
        self.assertIn('gemini extensions config eden', done['structuredContent']['host_note'])
        self.assertNotIn(KEY, done['structuredContent']['host_note'])

        # A fresh server in the same home finds it at startup, with no EDEN_API_KEY set.
        again = self.client()
        self.assertFalse(again.tool('list_builds')['isError'])
        self.assertEqual(untracked(), before)  # nothing written inside the repo
        self.assertFalse([path for path in ROOT.rglob('credentials*') if '.git' not in path.parts])

    def test_log_in_sends_its_own_mode(self):
        client = self.client(name='Claude Code')
        self.assertEqual(client.tool('log_in', scope='read')['structuredContent']['mode'], 'log_in')
        self.assertEqual(self.sent('/start')[0][2], {'client': 'claude-code', 'mode': 'log_in', 'scope': 'read'})

    def test_a_stored_key_for_another_eden_is_not_used(self):
        saved = Path(self.home.name) / '.config' / 'eden'
        saved.mkdir(parents=True)
        (saved / 'credentials.json').write_text(json.dumps({'base_url': 'https://elsewhere.example', 'api_key': KEY, 'project': PROJECT}))
        reply = self.client().tool('list_builds')
        self.assertEqual(json.loads(reply['content'][0]['text'])['error'], 'no_api_key')
        self.assertIn('sign_up', reply['content'][0]['text'])

    def test_the_env_key_beats_a_stored_one(self):
        saved = Path(self.home.name) / '.config' / 'eden'
        saved.mkdir(parents=True)
        (saved / 'credentials.json').write_text(json.dumps({'base_url': self.url, 'api_key': 'edk_' + 'x' * 30, 'project': PROJECT}))
        client = self.client(extra={'EDEN_API_KEY': KEY})
        self.assertFalse(client.tool('list_builds')['isError'])

    def test_denied_expired_and_used_codes_stop_with_a_reason_and_hold_nothing(self):
        for answer, code in (((400, {'error': 'access_denied'}), 'sign_in_denied'), ((400, {'error': 'expired_token'}), 'sign_in_expired'),
                             ((400, {'error': 'invalid_grant'}), 'sign_in_failed')):
            client = self.client()
            client.tool('sign_up')
            self.eden.tokens[:] = [answer]
            reply = client.tool('sign_up', wait=True)
            self.assertTrue(reply['isError'])
            body = json.loads(reply['content'][0]['text'])
            self.assertEqual(body['error'], code)
            self.assertEqual(body['legal_next'][0]['move'], 'sign_up')
            self.assertNotIn(DEVICE, reply['content'][0]['text'])
            self.assertFalse((Path(self.home.name) / '.config').exists())
            self.assertEqual(json.loads(client.tool('list_builds')['content'][0]['text'])['error'], 'no_api_key')
            # wait with nothing pending starts a fresh sign-in, it does not poll a dead code
            before = len(self.sent('/token'))
            self.assertEqual(client.tool('sign_up', wait=True)['structuredContent']['state'], 'pending')
            self.assertEqual(len(self.sent('/token')), before)

    def test_rate_limit_is_explained(self):
        self.eden.start = (429, {'error': 'rate_limited', 'retry_after': 30})
        reply = self.client().tool('sign_up')
        body = json.loads(reply['content'][0]['text'])
        self.assertTrue(reply['isError'])
        self.assertEqual((body['error'], body['retry_after']), ('rate_limited', 30))

    def test_a_repeat_call_without_wait_shows_the_same_link_and_starts_nothing_new(self):
        client = self.client()
        first = client.tool('sign_up')['structuredContent']
        second = client.tool('sign_up')['structuredContent']
        self.assertEqual((first['link'], first['code']), (second['link'], second['code']))
        self.assertEqual(len(self.sent('/start')), 1)

    def test_bad_arguments_are_refused_before_anything_is_sent(self):
        client = self.client()
        for arguments in ({'client': 'netscape'}, {'scope': 'root'}, {'wait': 'yes'}, {'device_code': 'x'}, {'api_key': KEY}):
            self.assertTrue(client.tool('sign_up', **arguments)['isError'], arguments)
        self.assertEqual(self.eden.seen, [])

    def test_the_tools_are_listed_and_take_no_key(self):
        tools = {tool['name']: tool for tool in self.client().send('tools/list')['result']['tools']}
        for name in ('sign_up', 'log_in'):
            self.assertEqual(set(tools[name]['inputSchema']['properties']), {'client', 'scope', 'wait'})
            self.assertEqual(tools[name]['inputSchema']['required'], [])


class Polling(Case):
    """The polling rules, with a fake clock so nothing really sleeps."""

    def tools(self):
        now = [0.0]
        self.slept = []

        def sleep(seconds):
            self.slept.append(seconds)
            now[0] += seconds
        api = eden_mcp.Api(self.url, None)
        self.now = now
        return eden_mcp.Tools(api, store=eden_mcp.KeyStore(self.url, {'HOME': self.home.name}), sleep=sleep, clock=lambda: now[0])

    def test_it_waits_the_interval_and_slows_down_when_told(self):
        tools = self.tools()
        tools.sign_up()
        self.eden.tokens[:] = [PENDING, SLOW, SLOW, SUCCESS]
        self.assertEqual(tools.sign_up(wait=True)['state'], 'claimed')
        self.assertEqual(self.slept, [1.0, 2.0, 7.0])  # given 2 (> 1), then 2 is not an increase so +5 (RFC 8628)

    def test_one_call_waits_at_most_55_seconds_then_says_still_pending(self):
        tools = self.tools()
        tools.sign_up()
        reply = tools.sign_up(wait=True)  # the stand-in answers pending forever
        self.assertEqual(reply['state'], 'pending')
        self.assertLessEqual(sum(self.slept), eden_mcp.MAX_WAIT_SECONDS)
        self.assertGreaterEqual(sum(self.slept), 50)
        self.assertEqual(reply['legal_next'][1]['arguments'], {'wait': True})
        self.eden.tokens[:] = [SUCCESS]
        self.assertEqual(tools.sign_up(wait=True)['state'], 'claimed')  # the same flow carries on

    def test_the_local_ten_minutes_end_it_even_if_eden_still_says_pending(self):
        tools = self.tools()
        tools.sign_up()
        self.now[0] = 601
        with self.assertRaises(eden_mcp.EdenRefused) as raised:
            tools.sign_up(wait=True)
        self.assertEqual(raised.exception.code, 'sign_in_expired')
        self.assertEqual(self.sent('/token'), [])

    def test_a_reply_with_a_malformed_key_is_not_stored(self):
        tools = self.tools()
        tools.sign_up()
        self.eden.tokens[:] = [(200, {**SUCCESS[1], 'api_key': 'not-a-key'})]
        with self.assertRaises(eden_mcp.EdenRefused):
            tools.sign_up(wait=True)
        self.assertIsNone(tools.api._key)
        self.assertFalse((Path(self.home.name) / '.config').exists())


class Machine(unittest.TestCase):
    def test_only_pending_polls_and_every_end_can_start_again(self):
        self.assertEqual(set(eden_mcp.SIGNIN_TRANSITIONS), {'idle', 'pending', 'claimed', 'denied', 'expired', 'failed'})
        for end in ('claimed', 'denied', 'expired', 'failed'):
            self.assertEqual(eden_mcp.SIGNIN_TRANSITIONS[end], {'pending'})
        self.assertEqual(eden_mcp.SIGNIN_TRANSITIONS['idle'], {'pending'})

    def test_an_illegal_move_is_refused_and_an_ended_flow_holds_no_secret(self):
        flow = eden_mcp.SignIn('log_in', 'other', None, STARTED, 0.0)
        self.assertEqual(flow.device_code, DEVICE)
        flow.move('denied')
        with self.assertRaises(eden_mcp.EdenRefused):
            flow.move('claimed')  # denied cannot become claimed
        with self.assertRaises(eden_mcp.EdenRefused):
            flow.device_code
        self.assertNotIn(DEVICE, repr(vars(flow)))

    def test_the_host_is_detected_from_its_name(self):
        for name, client in (('claude-code', 'claude-code'), ('Codex', 'codex'), ('kimi-code', 'kimi'), ('cursor-vscode', 'cursor'), ('gemini-cli-mcp-client', 'gemini-cli'),
                             ('antigravity', 'antigravity'), ('Estelle', 'estelle'), ('something', 'other'), (None, 'other'), (5, 'other')):
            self.assertEqual(eden_mcp.detect_client(name), client)


class Store(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)

    def test_the_file_is_owner_only_and_round_trips(self):
        store = eden_mcp.KeyStore('http://127.0.0.1:1', {'HOME': self.home.name})
        self.assertEqual(store.save(KEY, PROJECT), 'file')
        self.assertEqual(stat.S_IMODE(store.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(store.path.parent.stat().st_mode), 0o700)
        self.assertEqual(store.load(), KEY)
        self.assertEqual(eden_mcp.KeyStore('http://127.0.0.1:2', {'HOME': self.home.name}).load(), None)
        self.assertEqual(sorted(os.listdir(store.path.parent)), ['credentials.json'])  # no temp file left behind

    def test_a_key_that_is_not_an_eden_key_is_never_written_or_handed_on(self):
        store = eden_mcp.KeyStore('http://127.0.0.1:1', {'HOME': self.home.name})
        for bad in ('x', 'edk_ a b', 'edk_x\nadd-generic-password -s evil'):
            self.assertEqual(store.save(bad, None), 'this_session_only')
        self.assertFalse(store.path.exists())

    def test_nowhere_to_write_means_this_session_only(self):
        blocker = Path(self.home.name) / 'file'
        blocker.write_text('x')
        self.assertEqual(eden_mcp.KeyStore('http://127.0.0.1:1', {'HOME': str(blocker)}).save(KEY, None), 'this_session_only')

    @unittest.skipUnless(sys.platform != 'win32', 'the stand-in for the keychain tool is a shell-less python script')
    def test_the_keychain_gets_the_key_on_stdin_never_in_argv(self):
        tools_dir = Path(self.home.name) / 'bin'
        tools_dir.mkdir()
        log = Path(self.home.name) / 'argv.log'
        vault = Path(self.home.name) / 'vault'
        (tools_dir / 'security').write_text(
            '#!' + sys.executable + '\nimport sys\nopen(%r, "a").write(" ".join(sys.argv[1:]) + "\\n")\n'
            'if sys.argv[1] == "-i":\n    line = sys.stdin.read().split()\n    open(%r, "w").write(line[line.index("-w") + 1])\n'
            'elif sys.argv[1] == "find-generic-password":\n    import os\n    print(open(%r).read() if os.path.exists(%r) else "", end="")\n' % (str(log), str(vault), str(vault), str(vault)))
        (tools_dir / 'security').chmod(0o755)
        old = os.environ['PATH']
        os.environ['PATH'] = str(tools_dir) + os.pathsep + old
        self.addCleanup(os.environ.__setitem__, 'PATH', old)
        store = eden_mcp.KeyStore(eden_mcp.DEFAULT_URL, {'HOME': self.home.name}, platform='darwin')
        self.assertTrue(store.use_keychain)
        self.assertEqual(store.save(KEY, PROJECT), 'keychain')
        self.assertFalse(store.path.exists())  # the keychain took it, so no second copy on disk
        self.assertNotIn(KEY, log.read_text())
        self.assertEqual(store.load(), KEY)
        self.assertFalse(eden_mcp.KeyStore(eden_mcp.DEFAULT_URL, {'HOME': self.home.name, 'EDEN_KEYCHAIN': 'off'}, platform='darwin').use_keychain)
        self.assertFalse(eden_mcp.KeyStore('http://127.0.0.1:8787', {'HOME': self.home.name}, platform='darwin').use_keychain)
        self.assertFalse(eden_mcp.KeyStore(eden_mcp.DEFAULT_URL, {'HOME': self.home.name}, platform='linux').use_keychain)


if __name__ == '__main__':
    unittest.main()
