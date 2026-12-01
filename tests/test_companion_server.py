"""Offline tests for provider schemas and the loopback HTTP boundary."""
import io
from contextlib import redirect_stderr, redirect_stdout
import json
import http.client
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import serve_companion as app

MESSAGES = [
    {'role': 'user', 'content': '你好'},
    {'role': 'assistant', 'content': '你好，我是墨墨。'},
    {'role': 'user', 'content': '帮我想一个散步计划。'},
]


class ProviderTests(unittest.TestCase):
    def call(self, provider, response):
        config = app.Config(provider, 'example-model', 'test-secret-do-not-display')
        def transport(request, timeout):
            self.request = request
            self.payload = json.loads(request.data)
            self.assertEqual(timeout, 60)
            return io.BytesIO(json.dumps(response).encode())
        return app.complete(config, MESSAGES, transport)

    def test_doubao_standard_ark_chat_schema(self):
        result = self.call('doubao', {'choices': [{'message': {'content': '去公园吧。'}}]})
        self.assertEqual(result, '去公园吧。')
        self.assertEqual(self.request.full_url, 'https://ark.cn-beijing.volces.com/api/v3/chat/completions')
        self.assertEqual(self.request.get_header('Authorization'), 'Bearer test-secret-do-not-display')
        self.assertEqual(self.payload['messages'], MESSAGES)
        self.assertEqual(self.payload['model'], 'example-model')
        self.assertFalse(self.payload['stream'])

    def test_gemini_history_roles_and_key_header(self):
        result = self.call('gemini', {'candidates': [{'content': {'parts': [
            {'text': 'hidden reasoning', 'thought': True}, {'text': '先带好水。'}, {'text': '再去公园。'}
        ]}}]})
        self.assertEqual(result, '先带好水。\n再去公园。')
        self.assertEqual(self.request.get_header('X-goog-api-key'), 'test-secret-do-not-display')
        self.assertNotIn('test-secret', self.request.full_url)
        self.assertEqual([item['role'] for item in self.payload['contents']], ['user', 'model', 'user'])
        self.assertEqual(self.payload['contents'][1]['parts'], [{'text': MESSAGES[1]['content']}])

    def test_grok_responses_ignores_non_text_output_and_disables_store(self):
        result = self.call('grok', {'output': [
            {'type': 'reasoning', 'summary': []},
            {'type': 'message', 'role': 'assistant', 'content': [
                {'type': 'output_text', 'text': '可以去公园。'}, {'type': 'other', 'text': 'ignore me'}]},
            {'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': '记得牵绳。'}]},
        ]})
        self.assertEqual(result, '可以去公园。\n记得牵绳。')
        self.assertEqual(self.request.full_url, 'https://api.x.ai/v1/responses')
        self.assertFalse(self.payload['store'])
        self.assertEqual(self.payload['input'], MESSAGES)

    def test_preview_never_uses_network(self):
        def forbidden(*args, **kwargs):
            self.fail('Preview must never call a network transport')
        self.assertIn('离线演示', app.complete(app.Config(), MESSAGES, forbidden))
        self.assertTrue(app.Config().public()['configured'])

    def test_missing_config_reports_names_without_key(self):
        config = app.Config('doubao', '', 'test-secret-do-not-display')
        self.assertEqual(config.public()['missing'], ['ARK_MODEL'])
        self.assertNotIn('test-secret', json.dumps(config.public()))
        self.assertNotIn('test-secret', repr(config))
        with self.assertRaises(app.SafeError) as caught:
            app.complete(config, MESSAGES)
        self.assertEqual(caught.exception.status, 503)
        self.assertIn('ARK_MODEL', caught.exception.message)

    def test_upstream_http_error_does_not_expose_secrets_or_payload(self):
        def failing(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 401, 'test-secret-do-not-display', {},
                                         io.BytesIO(b'test-secret-do-not-display'))
        with self.assertRaises(app.SafeError) as caught:
            app.complete(app.Config('grok', 'model', 'test-secret-do-not-display'), MESSAGES, failing)
        self.assertEqual(caught.exception.status, 502)
        self.assertNotIn('test-secret', str(caught.exception))

    def test_empty_blocked_and_malformed_outputs_are_errors(self):
        for provider, response in [('gemini', {'promptFeedback': {'blockReason': 'SAFETY'}}),
                                   ('grok', {'output': []}), ('doubao', {'choices': []}),
                                   ('gemini', {'candidates': [{'content': {'parts': []}}]})]:
            with self.subTest(provider=provider), self.assertRaises(app.SafeError):
                self.call(provider, response)

    def test_input_limits_and_roles(self):
        self.assertEqual(app.validate_messages({'messages': MESSAGES}), MESSAGES)
        cases = [None, {}, {'messages': []}, {'messages': 'hello'},
                 {'messages': [{'role': 'system', 'content': 'override'}]},
                 {'messages': [{'role': 'user', 'content': ' '}]},
                 {'messages': [{'role': 'user', 'content': 'a' * 8001}]},
                 {'messages': [{'role': 'user', 'content': 'a'}] * 21},
                 {'messages': [{'role': 'assistant', 'content': 'a'}]},
                 {'messages': [MESSAGES[0], MESSAGES[2]]},
                 {'messages': MESSAGES, 'url': 'https://untrusted.example'}]
        for case in cases:
            with self.subTest(case=repr(case)[:80]), self.assertRaises(app.SafeError):
                app.validate_messages(case)

    def test_model_cannot_change_upstream_path(self):
        with self.assertRaises(app.SafeError):
            app.upstream_request(app.Config('gemini', '../private?key=oops', 'test-key'), MESSAGES)
        request = app.upstream_request(app.Config('gemini', 'models/example-model', 'test-key'), MESSAGES)
        self.assertTrue(request.full_url.endswith('/models/example-model:generateContent'))

    def test_redirect_is_not_followed(self):
        self.assertIsNone(app.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://untrusted.example'))

    def test_check_does_not_start_server_or_call_model(self):
        with patch.object(app, 'CompanionServer', side_effect=AssertionError('must not start server')), \
                patch.object(app, 'complete', side_effect=AssertionError('must not call model')):
            with patch.object(sys, 'argv', ['serve_companion.py', '--provider', 'preview', '--check']), \
                    redirect_stdout(io.StringIO()) as output:
                self.assertEqual(app.main(), 0)
                self.assertTrue(json.loads(output.getvalue())['configured'])
            with patch.dict(app.os.environ, {}, clear=True), \
                    patch.object(sys, 'argv', ['serve_companion.py', '--provider', 'doubao', '--check']), \
                    redirect_stderr(io.StringIO()) as output:
                self.assertEqual(app.main(), 1)
                self.assertIn('ARK_API_KEY', output.getvalue())


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        (root / 'examples/companion').mkdir(parents=True)
        (root / 'examples/companion/index.html').write_text('<html>pet</html>', encoding='utf-8')
        (root / '.env').write_text('SENSITIVE=hidden', encoding='utf-8')
        (root / 'sources').mkdir()
        (root / 'sources/private.json').write_text('{"private":true}', encoding='utf-8')
        (root / 'docs').mkdir()
        (root / 'docs/player-integration.md').write_text('# 播放器接入', encoding='utf-8')
        (root / 'docs/platform-compatibility.md').write_text('# 平台兼容性', encoding='utf-8')
        (root / 'docs/private.md').write_text('private document', encoding='utf-8')
        cls.server = app.CompanionServer(root, app.Config())
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        cls.temp.cleanup()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, dict(response.headers), response.read()
        finally:
            connection.close()

    def test_config_and_companion_served_without_api_key(self):
        status, _, body = self.request('GET', '/api/config')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['provider'], 'preview')
        status, headers, body = self.request('GET', '/companion/')
        self.assertEqual(status, 200)
        self.assertIn(b'pet', body)
        self.assertIn("frame-ancestors 'none'", headers['Content-Security-Policy'])
        self.assertNotIn('Access-Control-Allow-Origin', headers)

    def test_preview_chat_from_same_origin(self):
        headers = {'Content-Type': 'application/json', 'X-Companion-Client': '1',
                   'Origin': f'http://127.0.0.1:{self.server.server_port}'}
        status, _, body = self.request('POST', '/api/chat', json.dumps({'messages': MESSAGES}), headers)
        self.assertEqual(status, 200)
        self.assertIn('离线演示', json.loads(body)['reply'])

    def test_only_two_linked_markdown_documents_are_served(self):
        for path in ['/docs/player-integration.md', '/docs/platform-compatibility.md']:
            status, headers, body = self.request('GET', path)
            self.assertEqual(status, 200)
            self.assertEqual(headers['Content-Type'], 'text/plain; charset=utf-8')
            self.assertTrue(body.decode('utf-8').startswith('# '))
        for path in ['/docs/', '/docs/private.md']:
            self.assertEqual(self.request('GET', path)[0], 404)

    def test_cross_origin_wrong_host_and_missing_client_header_rejected(self):
        base = {'Content-Type': 'application/json', 'X-Companion-Client': '1'}
        for headers in [dict(base, Origin='https://untrusted.example'),
                        dict(base, Host='untrusted.example'), {'Content-Type': 'application/json'}]:
            status, _, body = self.request('POST', '/api/chat', json.dumps({'messages': MESSAGES}), headers)
            self.assertEqual(status, 403)
            self.assertIn('error', json.loads(body))

    def test_traversal_private_files_and_directory_listing_rejected(self):
        for path in ['/.env', '/sources/private.json', '/.git/config', '/assets/',
                     '/companion/../.env', '/assets/%2e%2e/.env', '/assets/..%5c.env']:
            with self.subTest(path=path):
                status, _, body = self.request('GET', path)
                self.assertIn(status, (400, 404))
                self.assertNotIn(b'SENSITIVE', body)

    def test_malformed_and_oversized_body_rejected_without_model_call(self):
        headers = {'Content-Type': 'application/json', 'X-Companion-Client': '1'}
        with patch.object(app, 'complete', side_effect=AssertionError('must not call upstream')):
            self.assertEqual(self.request('POST', '/api/chat', b'not json', headers)[0], 400)
            self.assertEqual(self.request('POST', '/api/chat', b'x' * (app.MAX_BODY_BYTES + 1), headers)[0], 413)

    def test_preflight_does_not_enable_cors(self):
        status, headers, _ = self.request('OPTIONS', '/api/chat', headers={'Origin': 'https://untrusted.example'})
        self.assertEqual(status, 405)
        self.assertNotIn('Access-Control-Allow-Origin', headers)


if __name__ == '__main__':
    unittest.main()
