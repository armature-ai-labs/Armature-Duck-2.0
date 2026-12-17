import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from studio.ai_client import CompatibleClient, from_anthropic, to_anthropic
from studio.ai_connections import DEFAULT_URLS, Connections, AiError


class AnthropicTranslationTests(unittest.TestCase):
    def test_system_tools_and_tool_results_translate(self):
        tools = [{'type': 'function', 'function': {'name': 'dom_describe', 'description': 'Read UI',
                                                   'parameters': {'type': 'object', 'properties': {'route': {'type': 'string'}}}}}]
        msgs = [
            {'role': 'system', 'content': 'You are System Junior.'},
            {'role': 'user', 'content': 'Check the servos page'},
            {'role': 'assistant', 'content': 'Looking.', 'tool_calls': [
                {'id': 'tu_1', 'type': 'function', 'function': {'name': 'dom_describe', 'arguments': '{"route": "/servos"}'}}]},
            {'role': 'tool', 'tool_call_id': 'tu_1', 'content': '{"ok": true}'},
        ]
        p = to_anthropic(msgs, tools=tools, max_tokens=100, model='claude-x')
        self.assertEqual(p['system'], 'You are System Junior.')
        self.assertEqual(p['model'], 'claude-x')
        self.assertEqual([m['role'] for m in p['messages']], ['user', 'assistant', 'user'])
        use = p['messages'][1]['content'][-1]
        self.assertEqual((use['type'], use['id'], use['name'], use['input']), ('tool_use', 'tu_1', 'dom_describe', {'route': '/servos'}))
        res = p['messages'][2]['content'][0]
        self.assertEqual((res['type'], res['tool_use_id']), ('tool_result', 'tu_1'))
        self.assertEqual(p['tools'][0]['input_schema']['properties']['route']['type'], 'string')
        self.assertEqual(p['tool_choice'], {'type': 'auto'})

    def test_consecutive_same_role_turns_merge(self):
        p = to_anthropic([{'role': 'user', 'content': 'a'}, {'role': 'tool', 'tool_call_id': 'x', 'content': 'r'}])
        self.assertEqual(len(p['messages']), 1)
        self.assertEqual([b['type'] for b in p['messages'][0]['content']], ['text', 'tool_result'])

    def test_response_maps_to_openai_shape(self):
        msg = from_anthropic({'content': [{'type': 'text', 'text': 'Hi'},
                                          {'type': 'tool_use', 'id': 't9', 'name': 'get_logs', 'input': {'limit': 5}}]})
        self.assertEqual(msg['content'], 'Hi')
        self.assertEqual(msg['tool_calls'][0]['function']['name'], 'get_logs')
        self.assertEqual(json.loads(msg['tool_calls'][0]['function']['arguments']), {'limit': 5})
        with self.assertRaises(AiError):
            from_anthropic({'nope': 1})


class AnthropicWireTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                self.server.seen.append((self.path, dict(self.headers), body))
                data = json.dumps(self.server.reply).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.server.seen = []
        self.config = {'provider': 'anthropic', 'base_url': f'http://127.0.0.1:{self.server.server_port}/v1',
                       'model': 'claude-test', 'auth_mode': 'bearer', 'api_key': 'sk-ant-secret'}

    def test_agent_call_uses_messages_endpoint_and_key_header(self):
        self.server.reply = {'content': [{'type': 'tool_use', 'id': 'a1', 'name': 'dom_describe', 'input': {}}]}
        out = CompatibleClient().complete_agent(self.config, [{'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'q'}],
                                                tools=[{'type': 'function', 'function': {'name': 'dom_describe', 'parameters': {}}}])
        path, headers, body = self.server.seen[0]
        self.assertEqual(path, '/v1/messages')
        self.assertEqual(headers.get('x-api-key'), 'sk-ant-secret')
        self.assertEqual(headers.get('anthropic-version'), '2023-06-01')
        self.assertNotIn('Authorization', headers)
        self.assertEqual(body['system'], 's')
        self.assertEqual(out['tool_calls'][0]['function']['name'], 'dom_describe')

    def test_plain_complete_redacts_key(self):
        self.server.reply = {'content': [{'type': 'text', 'text': 'echo sk-ant-secret ok'}]}
        out = CompatibleClient().complete(self.config, [{'role': 'user', 'content': 'hello'}], max_tokens=32)
        self.assertEqual(out, 'echo [REDACTED] ok')


class PresetTests(unittest.TestCase):
    def test_presets_fill_default_base_url(self):
        with tempfile.TemporaryDirectory() as d:
            store = Connections(d)
            for provider in ('anthropic', 'openai', 'gemini', 'openrouter'):
                item = store.save({'name': provider, 'provider': provider, 'model': 'm', 'api_key': 'k1'})
                self.assertEqual(item['base_url'], DEFAULT_URLS[provider])


if __name__ == '__main__':
    unittest.main()
