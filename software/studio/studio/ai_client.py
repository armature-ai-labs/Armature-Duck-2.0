"""Bounded, non-streaming Chat Completions adapter. No retries or redirects."""
import http.client
import json
import re
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit

from .ai_connections import AiError, base_url

BODY_LIMIT = 65536
ANTHROPIC_VERSION = '2023-06-01'
OUTPUT_LIMIT = 4000


class RequestControl:
    """Interrupt connected I/O, including a response owned by HTTPResponse.

    Python's OS DNS resolver cannot be interrupted here. An expired resolution/
    connect is checked before sending any request or credentials. Connection and
    TLS setup also retain their socket timeout.
    """
    def __init__(self):
        self.stopped = threading.Event()
        self._lock = threading.Lock()
        self._socket = None

    @staticmethod
    def _shutdown(sock):
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass

    def bind(self, sock):
        with self._lock:
            self._socket = sock
            stopped = self.stopped.is_set()
        if stopped:
            self._shutdown(sock)
        self.check()

    def cancel(self):
        self.stopped.set()
        with self._lock:
            sock = self._socket
        self._shutdown(sock)

    def unbind(self):
        with self._lock:
            self._socket = None

    def check(self):
        if self.stopped.is_set():
            raise TimeoutError()


def validate_messages(messages):
    if not isinstance(messages, list) or not 1 <= len(messages) <= 12:
        raise AiError('validation', 'Conversation supports up to 12 messages; clear and retry')
    total = 0
    for index, message in enumerate(messages):
        if (not isinstance(message, dict) or set(message) != {'role','content'}
                or message['role'] != ('user' if index % 2 == 0 else 'assistant')
                or not isinstance(message['content'], str) or not message['content'].strip()
                or len(message['content']) > (2000 if index % 2 == 0 else OUTPUT_LIMIT)
                or '\x00' in message['content']):
            raise AiError('validation', 'Invalid message format (max 2000 chars for user, 4000 for assistant)')
        total += len(message['content'])
    if total > 12000 or messages[-1]['role'] != 'user':
        raise AiError('validation', 'Conversation too long or invalid turn order; clear and retry')
    return messages


def _image_block(part):
    """OpenAI-style image_url part with a base64 data URL -> Anthropic image block (None if not convertible)."""
    url = ((part.get('image_url') or {}).get('url') if isinstance(part.get('image_url'), dict) else part.get('image_url')) or ''
    m = re.match(r'^data:(image/(?:jpeg|png|gif|webp));base64,(.+)$', str(url), re.S)
    if not m:
        return None
    return {'type': 'image', 'source': {'type': 'base64', 'media_type': m.group(1), 'data': m.group(2)}}


def _blocks(content):
    """Normalize Anthropic message content to a list of blocks (OpenAI image_url parts become image blocks)."""
    if isinstance(content, list):
        out = []
        for part in content:
            if isinstance(part, dict) and part.get('type') == 'image_url':
                block = _image_block(part)
                if block:
                    out.append(block)
            else:
                out.append(part)
        return out
    return [{'type': 'text', 'text': str(content)}] if str(content or '').strip() else []


def to_anthropic(messages, tools=None, max_tokens=512, model=''):
    """Translate OpenAI-style chat messages/tools into an Anthropic Messages API payload."""
    system_parts, out = [], []

    def push(role, blocks):
        if not blocks:
            return
        if out and out[-1]['role'] == role:
            out[-1]['content'] = _blocks(out[-1]['content']) + blocks
        else:
            out.append({'role': role, 'content': blocks})

    for m in messages:
        role, content = m.get('role'), m.get('content')
        if role == 'system':
            if isinstance(content, str) and content.strip():
                system_parts.append(content)
        elif role == 'user':
            push('user', _blocks(content))
        elif role == 'assistant':
            blocks = _blocks(content)
            for tc in m.get('tool_calls') or []:
                fn = tc.get('function') or {}
                raw = fn.get('arguments') or '{}'
                try:
                    args = json.loads(raw) if isinstance(raw, str) else dict(raw)
                except (ValueError, TypeError):
                    args = {}
                if not isinstance(args, dict):
                    args = {}
                blocks.append({'type': 'tool_use', 'id': str(tc.get('id') or fn.get('name') or 'call'),
                               'name': str(fn.get('name') or ''), 'input': args})
            push('assistant', blocks)
        elif role == 'tool':
            push('user', [{'type': 'tool_result', 'tool_use_id': str(m.get('tool_call_id') or ''),
                           'content': str(content or '')}])
    payload = {'model': model, 'max_tokens': max_tokens, 'messages': out}
    if system_parts:
        payload['system'] = '\n\n'.join(system_parts)
    if tools:
        payload['tools'] = [{'name': t['function']['name'],
                             'description': t['function'].get('description', ''),
                             'input_schema': t['function'].get('parameters') or {'type': 'object', 'properties': {}}}
                            for t in tools if isinstance(t, dict) and t.get('function')]
        payload['tool_choice'] = {'type': 'auto'}
    return payload


def from_anthropic(data):
    """Translate an Anthropic Messages response into an OpenAI-style message dict."""
    if not isinstance(data, dict) or not isinstance(data.get('content'), list):
        raise AiError('malformed', 'Provider did not return valid agent message', 502)
    text, calls = [], []
    for b in data['content']:
        if not isinstance(b, dict):
            continue
        if b.get('type') == 'text' and isinstance(b.get('text'), str):
            text.append(b['text'])
        elif b.get('type') == 'tool_use':
            calls.append({'id': str(b.get('id') or ''), 'type': 'function',
                          'function': {'name': str(b.get('name') or ''),
                                       'arguments': json.dumps(b.get('input') or {}, ensure_ascii=False)}})
    msg = {'content': ''.join(text)}
    if calls:
        msg['tool_calls'] = calls
    return msg


class CompatibleClient:
    def __init__(self, timeout=15):
        self.timeout = timeout
        self._gate = threading.BoundedSemaphore(2)

    def _post_chat(self, config, payload, cancel=None, path='/chat/completions'):
        control = cancel if cancel is not None else RequestControl()
        if not self._gate.acquire(blocking=False):
            raise AiError('busy', 'AI request already in progress; retry shortly', 429)
        connection = response = watchdog = None
        try:
            control.check()
            url = urlsplit(base_url(config['base_url']))
            cls = http.client.HTTPSConnection if url.scheme == 'https' else http.client.HTTPConnection
            connection = cls(url.hostname, url.port, timeout=self.timeout)
            deadline = time.monotonic() + self.timeout
            watchdog = threading.Timer(self.timeout, control.cancel)
            watchdog.daemon = True
            watchdog.start()
            body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            headers = {'Content-Type':'application/json', 'Accept':'application/json'}
            if config.get('provider') == 'anthropic':
                headers['anthropic-version'] = ANTHROPIC_VERSION
                if config['auth_mode'] == 'bearer':
                    headers['x-api-key'] = config['api_key']
            elif config['auth_mode'] == 'bearer':
                headers['Authorization'] = 'Bearer ' + config['api_key']
            connection.connect()
            control.bind(connection.sock)
            if time.monotonic() >= deadline:
                raise TimeoutError()
            connection.request('POST', (url.path.rstrip('/') or '') + path, body, headers)
            response = connection.getresponse()
            control.check()
            if response.status != 200:
                code, message = {
                    401:('auth','API Key is invalid or inactive'),
                    403:('forbidden','Provider denied access; check model permissions'),
                    404:('not_found','Model or endpoint not found; check Base URL and Model ID'),
                    429:('rate_limit','Provider rate-limited or out of quota'),
                }.get(response.status, ('redirect','Provider redirect rejected; provide final endpoint URL')
                      if 300 <= response.status < 400 else ('provider','Provider request failed'))
                raise AiError(code,message,502)
            parts, size = [], 0
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError()
                control.check()
                part = response.read1(min(8192, BODY_LIMIT + 1 - size))
                control.check()
                if not part:
                    break
                parts.append(part)
                size += len(part)
                if size > BODY_LIMIT:
                    raise AiError('oversize','Provider response exceeded size limit',502)
            control.check()
            return json.loads(b''.join(parts))
        except socket.gaierror:
            if control.stopped.is_set():
                raise AiError('timeout','AI request timed out or cancelled; retry shortly',504) from None
            raise AiError('dns','Unable to resolve provider host; check network and Base URL',502) from None
        except ssl.SSLError:
            if control.stopped.is_set():
                raise AiError('timeout','AI request timed out or cancelled; retry shortly',504) from None
            raise AiError('tls','Provider HTTPS certificate or TLS handshake failed',502) from None
        except (TimeoutError, socket.timeout):
            raise AiError('timeout','AI request timed out; retry shortly',504) from None
        except (OSError, http.client.HTTPException):
            if control.stopped.is_set():
                raise AiError('timeout','AI request timed out or cancelled; retry shortly',504) from None
            raise AiError('provider','Unable to reach provider; check service and network',502) from None
        except AiError:
            raise
        except (ValueError, RecursionError):
            raise AiError('malformed','Provider did not return valid JSON',502) from None
        finally:
            if watchdog:
                watchdog.cancel()
            control.unbind()
            try:
                if response:
                    response.close()
                if connection:
                    connection.close()
            finally:
                self._gate.release()

    def complete(self, config, messages, *, max_tokens=512, cancel=None):
        validate_messages(messages)
        if config.get('provider') == 'anthropic':
            data = {'choices': [{'message': from_anthropic(self._post_chat(
                config, to_anthropic(messages, max_tokens=max_tokens, model=config['model']), cancel=cancel, path='/messages'))}]}
        else:
            data = self._post_chat(config, {'model':config['model'], 'messages':messages, 'stream':False, 'max_tokens':max_tokens}, cancel=cancel)
        try:
            result = data['choices'][0]['message']['content']
            if not isinstance(result,str) or not result.strip():
                raise ValueError()
        except (ValueError, TypeError, KeyError, IndexError):
            raise AiError('malformed','Provider did not return valid text content',502) from None
        if len(result) > OUTPUT_LIMIT:
            raise AiError('oversize','Provider text response exceeded length limit',502)
        key = config.get('api_key')
        return result.replace(key,'[REDACTED]') if key else result

    def complete_agent(self, config, messages, *, tools=None, max_tokens=2048, cancel=None):
        """Run an agent chat completion supporting system/tool messages and OpenAI tool_calls."""
        if config.get('provider') == 'anthropic':
            payload = to_anthropic(messages, tools=tools, max_tokens=max_tokens, model=config['model'])
            data = {'choices': [{'message': from_anthropic(self._post_chat(config, payload, cancel=cancel, path='/messages'))}]}
        else:
            payload = {'model': config['model'], 'messages': messages, 'stream': False, 'max_tokens': max_tokens}
            if tools:
                payload['tools'] = tools
                payload['tool_choice'] = 'auto'
            data = self._post_chat(config, payload, cancel=cancel)
        try:
            msg = data['choices'][0]['message']
        except (TypeError, KeyError, IndexError):
            raise AiError('malformed', 'Provider did not return valid agent message', 502) from None
        key = config.get('api_key')
        text = msg.get('content')
        text = text.replace(key, '[REDACTED]') if (isinstance(text, str) and key) else (text or '')
        tool_calls = msg.get('tool_calls') or []
        if not tool_calls and isinstance(text, str) and text.strip().startswith('{') and '"tool"' in text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict) and isinstance(parsed.get('tool'), str):
                    tool_calls = [{'id': 'json-0', 'type': 'function', 'function': {'name': parsed['tool'], 'arguments': json.dumps(parsed.get('args') or {})}}]
            except ValueError:
                pass
        return {'text': text[:OUTPUT_LIMIT], 'tool_calls': tool_calls}
