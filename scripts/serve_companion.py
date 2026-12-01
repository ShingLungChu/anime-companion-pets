#!/usr/bin/env python3
"""Run a loopback-only pet chat example with optional model API connections.

Python 3.10+ standard library only. This is an independent local application,
not an installer or replacement for a platform's official client.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import socket
import sys
from typing import Callable
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent.parent
ENV_NAMES = {
    'doubao': ('ARK_API_KEY', 'ARK_MODEL'),
    'gemini': ('GEMINI_API_KEY', 'GEMINI_MODEL'),
    'grok': ('XAI_API_KEY', 'XAI_MODEL'),
}
MAX_BODY_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_MESSAGES = 20
MAX_MESSAGE_CHARS = 8000
MAX_TOTAL_CHARS = 24000
MIME_TYPES = {
    '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
    '.png': 'image/png', '.gif': 'image/gif', '.mp4': 'video/mp4', '.webp': 'image/webp',
    '.md': 'text/plain; charset=utf-8',
}


class SafeError(Exception):
    """Only intentionally public error messages may cross the HTTP boundary."""

    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class Config:
    provider: str = 'preview'
    model: str = ''
    api_key: str = field(default='', repr=False)

    @classmethod
    def from_environment(cls, provider: str) -> Config:
        if provider == 'preview':
            return cls()
        key_name, model_name = ENV_NAMES[provider]
        return cls(provider, os.environ.get(model_name, '').strip(),
                   os.environ.get(key_name, '').strip())

    def public(self) -> dict:
        missing = []
        if self.provider != 'preview':
            key_name, model_name = ENV_NAMES[self.provider]
            if not self.api_key:
                missing.append(key_name)
            if not self.model:
                missing.append(model_name)
        return {'provider': self.provider, 'model': self.model,
                'configured': not missing, 'missing': missing}

    def require_ready(self) -> None:
        missing = self.public()['missing']
        if missing:
            raise SafeError(503, '请先设置环境变量：' + '、'.join(missing) + '。')
        if self.provider == 'preview':
            return
        # Model IDs are configuration, never a user-supplied URL or path.
        model = self.model.removeprefix('models/') if self.provider == 'gemini' else self.model
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,199}', model):
            raise SafeError(503, '模型 ID 格式无效，请填写平台控制台提供的模型或推理接入点 ID。')
        if any(ord(char) < 33 or ord(char) > 126 for char in self.api_key):
            raise SafeError(503, 'API 密钥格式无效，请重新配置对应环境变量。')


def validate_messages(value: object) -> list[dict[str, str]]:
    if not isinstance(value, dict) or set(value) != {'messages'}:
        raise SafeError(400, '请求必须包含 messages 数组。')
    messages = value['messages']
    if not isinstance(messages, list) or not 1 <= len(messages) <= MAX_MESSAGES:
        raise SafeError(400, '每次请求需要 1 至 20 条消息，请开始新对话后再试。')
    cleaned = []
    total = 0
    for message in messages:
        if not isinstance(message, dict) or set(message) != {'role', 'content'}:
            raise SafeError(400, '消息需要 role 和 content 字段。')
        role, content = message['role'], message['content']
        if role not in ('user', 'assistant') or not isinstance(content, str) or not content.strip():
            raise SafeError(400, '消息角色或内容无效。')
        if len(content) > MAX_MESSAGE_CHARS:
            raise SafeError(400, '单条消息不能超过 8000 字符。')
        total += len(content)
        cleaned.append({'role': role, 'content': content})
    if total > MAX_TOTAL_CHARS:
        raise SafeError(400, '对话总长度不能超过 24000 字符，请开始新对话。')
    if cleaned[0]['role'] != 'user' or cleaned[-1]['role'] != 'user':
        raise SafeError(400, '对话必须以用户消息开始和结束。')
    if any(a['role'] == b['role'] for a, b in zip(cleaned, cleaned[1:])):
        raise SafeError(400, '用户与助手消息需要交替出现。')
    return cleaned


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward an API key to a redirected host.
        return None


def upstream_request(config: Config, messages: list[dict[str, str]]) -> urllib.request.Request:
    config.require_ready()
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    if config.provider == 'gemini':
        model = config.model.removeprefix('models/')
        url = 'https://generativelanguage.googleapis.com/v1beta/models/' + urllib.parse.quote(model, safe='') + ':generateContent'
        headers['x-goog-api-key'] = config.api_key
        payload = {'contents': [
            {'role': 'model' if message['role'] == 'assistant' else 'user',
             'parts': [{'text': message['content']}]} for message in messages
        ]}
    elif config.provider == 'grok':
        url = 'https://api.x.ai/v1/responses'
        headers['Authorization'] = 'Bearer ' + config.api_key
        payload = {'model': config.model, 'input': messages, 'store': False}
    elif config.provider == 'doubao':
        url = 'https://ark.cn-beijing.volces.com/api/v3/chat/completions'
        headers['Authorization'] = 'Bearer ' + config.api_key
        payload = {'model': config.model, 'messages': messages, 'stream': False}
    else:
        raise SafeError(400, '离线预览不使用模型接口。')
    return urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'),
                                  headers=headers, method='POST')


def response_text(provider: str, data: object) -> str:
    try:
        if provider == 'doubao':
            result = data['choices'][0]['message']['content']
        elif provider == 'gemini':
            parts = data['candidates'][0]['content']['parts']
            result = '\n'.join(part['text'] for part in parts
                               if isinstance(part, dict) and isinstance(part.get('text'), str)
                               and not part.get('thought', False))
        else:
            result = '\n'.join(
                part['text'] for output in data['output']
                if isinstance(output, dict) and output.get('type') == 'message'
                and output.get('role') == 'assistant'
                for part in output.get('content', [])
                if isinstance(part, dict) and part.get('type') == 'output_text'
                and isinstance(part.get('text'), str))
    except (KeyError, IndexError, TypeError, AttributeError):
        raise SafeError(502, '模型未返回可显示的文本，请检查模型能力或换一个问题。') from None
    if not isinstance(result, str) or not result.strip():
        raise SafeError(502, '模型未返回可显示的文本，请检查模型能力或换一个问题。')
    return result.strip()


def complete(config: Config, messages: list[dict[str, str]],
             transport: Callable | None = None) -> str:
    config.require_ready()
    if config.provider == 'preview':
        return '这是离线演示回复，没有调用 AI 接口。墨墨和伙伴们已经准备好陪你聊天；配置模型后重新启动即可接入真实对话。'
    request = upstream_request(config, messages)
    transport = transport or urllib.request.build_opener(NoRedirect()).open
    try:
        with transport(request, timeout=60) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise SafeError(502, '模型回复过大，请缩短问题后重试。')
        data = json.loads(raw)
    except urllib.error.HTTPError as error:
        error.close()
        if error.code == 429:
            raise SafeError(429, '模型平台请求过于频繁或额度不足，请稍后重试并检查额度。') from None
        if error.code in (401, 403):
            raise SafeError(502, '模型平台拒绝访问，请检查 API 密钥及模型权限。') from None
        raise SafeError(502, '模型平台拒绝了请求，请检查模型 ID、平台配置和服务状态。') from None
    except (TimeoutError, socket.timeout):
        raise SafeError(504, '等待模型回复超时，请稍后重试。') from None
    except (urllib.error.URLError, OSError):
        raise SafeError(502, '无法连接模型平台，请检查网络连接和代理配置。') from None
    except (ValueError, UnicodeError):
        raise SafeError(502, '模型平台返回了无法解析的回复，请稍后重试。') from None
    return response_text(config.provider, data)


class CompanionServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, root: Path, config: Config, port: int = 0):
        self.root = root.resolve()
        self.config = config
        super().__init__(('127.0.0.1', port), CompanionHandler)

    def handle_error(self, request, client_address):
        # A client disconnect must not print a traceback containing request data.
        pass


class CompanionHandler(BaseHTTPRequestHandler):
    server: CompanionServer
    server_version = 'CompanionExample'
    sys_version = ''

    def log_message(self, format, *args):
        pass

    def _send(self, status: int, body: bytes, content_type: str = 'application/json; charset=utf-8', head: bool = False):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _json(self, status: int, data: dict, head: bool = False):
        self._send(status, json.dumps(data, ensure_ascii=False).encode('utf-8'), head=head)

    def _guard(self) -> str:
        hosts = self.headers.get_all('Host') or []
        allowed = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
        if len(hosts) != 1 or hosts[0] not in allowed:
            raise SafeError(403, '仅允许通过本机地址访问此示例。')
        origins = self.headers.get_all('Origin') or []
        if origins and (len(origins) != 1 or origins[0] != 'http://' + hosts[0]):
            raise SafeError(403, '此示例不接受其他网站发起的请求。')
        try:
            url = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(url.path, errors='strict')
        except (ValueError, UnicodeError):
            raise SafeError(400, '请求路径无效。') from None
        if url.scheme or url.netloc or '\\' in path or '\0' in path or '..' in path.split('/'):
            raise SafeError(400, '请求路径无效。')
        return path

    def _static_path(self, path: str) -> Path:
        if path in ('/', '/companion', '/companion/'):
            path = '/companion/index.html'
        if path == '/demo/':
            path = '/demo/index.html'
        parts = path.lstrip('/').split('/')
        if any(part.startswith('.') for part in parts):
            raise SafeError(404, '文件不存在。')
        if parts[0] == 'companion' and len(parts) == 2 and parts[1] in {'index.html', 'app.js', 'styles.css'}:
            file = self.server.root / 'examples' / 'companion' / parts[1]
        elif path in {'/docs/player-integration.md', '/docs/platform-compatibility.md'}:
            file = self.server.root.joinpath(*parts)
        elif parts[0] in {'demo', 'assets', 'previews'}:
            file = self.server.root.joinpath(*parts)
        else:
            raise SafeError(404, '文件不存在。')
        file = file.resolve()
        if not file.is_relative_to(self.server.root) or file.suffix.lower() not in MIME_TYPES or not file.is_file():
            raise SafeError(404, '文件不存在。')
        return file

    def _get(self, head: bool = False):
        try:
            path = self._guard()
            if path == '/api/config':
                self._json(200, self.server.config.public(), head)
                return
            file = self._static_path(path)
            self._send(200, file.read_bytes(), MIME_TYPES[file.suffix.lower()], head)
        except SafeError as error:
            self._json(error.status, {'error': error.message}, head)
        except OSError:
            self._json(404, {'error': '文件暂时无法读取。'}, head)

    def do_GET(self):
        self._get()

    def do_HEAD(self):
        self._get(head=True)

    def do_OPTIONS(self):
        self._json(405, {'error': '不支持跨站请求。'})

    def do_POST(self):
        try:
            path = self._guard()
            if path != '/api/chat':
                raise SafeError(404, '接口不存在。')
            if self.headers.get('X-Companion-Client') != '1':
                raise SafeError(403, '请从本地宠物页面发送请求。')
            if self.headers.get_content_type() != 'application/json' or self.headers.get('Transfer-Encoding'):
                raise SafeError(415, '请求需要使用 JSON 和 Content-Length。')
            sizes = self.headers.get_all('Content-Length') or []
            if len(sizes) != 1 or not sizes[0].isdigit() or len(sizes[0]) > 10:
                raise SafeError(411, '缺少有效的请求长度。')
            size = int(sizes[0])
            if not 0 < size <= MAX_BODY_BYTES:
                raise SafeError(413, '请求过大或为空，请缩短对话后重试。')
            self.connection.settimeout(15)
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise SafeError(400, '请求内容不完整。')
            try:
                body = json.loads(raw)
            except (ValueError, UnicodeError):
                raise SafeError(400, '请求内容不是有效 JSON。') from None
            messages = validate_messages(body)
            self._json(200, {'reply': complete(self.server.config, messages)})
        except SafeError as error:
            self._json(error.status, {'error': error.message})
        except (TimeoutError, socket.timeout):
            self._json(408, {'error': '接收请求超时，请重新发送。'})


def main() -> int:
    parser = argparse.ArgumentParser(description='在本机运行宠物聊天示例；不安装或修改官方客户端。')
    parser.add_argument('--provider', choices=['preview', *ENV_NAMES], default='preview')
    parser.add_argument('--port', type=int, default=0, help='本机端口；默认 0 自动选择可用端口')
    parser.add_argument('--open', action='store_true', help='启动后在默认浏览器打开本地页面')
    parser.add_argument('--check', action='store_true', help='只检查配置，不启动服务或调用模型')
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('--port 必须在 0 至 65535 之间')
    config = Config.from_environment(args.provider)
    try:
        config.require_ready()
    except SafeError as error:
        print(error.message, file=sys.stderr)
        return 1
    if args.check:
        print(json.dumps(config.public(), ensure_ascii=False))
        return 0
    try:
        server = CompanionServer(ROOT, config, args.port)
    except OSError:
        print('无法绑定本机端口，请使用 --port 0 自动选择可用端口。', file=sys.stderr)
        return 1
    url = f'http://127.0.0.1:{server.server_port}/companion/'
    print(f'宠物页面：{url}', flush=True)
    print(f'模式：{args.provider}。按 Ctrl+C 停止服务。', flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
