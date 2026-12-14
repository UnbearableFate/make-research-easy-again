"""Opt-in real-host smoke test. Only the model is a deterministic loopback fixture.

Run after build_plugins.py. No host credentials or real research data are used.
"""

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIST = Path(__file__).resolve().parents[1] / 'dist'


class Model(BaseHTTPRequestHandler):
    """Issue a single shell tool call only when the installed skill body is present."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        conversation = request.get('messages', request.get('input'))
        text = json.dumps(conversation, ensure_ascii=False)
        ready = all(phrase in text for phrase in (
            "Reply in the user's preferred language", 'in English by default',
            'Silence is not consent', 'do not retry automatically',
        ))
        print(self.server.host, self.path, 'skill:', ready, flush=True)
        invoke = ready and not self.server.sent
        if invoke:
            self.server.sent = True
        elif self.server.sent and 'window 41-56' in json.dumps(conversation[-1]):
            self.server.done = True
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        if self.server.host == 'codex':
            self.openai_events(invoke)
        else:
            self.messages(invoke)

    def event(self, name, **values):
        payload = json.dumps(dict(type=name, **values))
        self.wfile.write(f'event: {name}\ndata: {payload}\n\n'.encode())

    def messages(self, invoke):
        usage = {'input_tokens': 10, 'output_tokens': 1}
        self.event('message_start', message={
            'id': 'msg_test', 'type': 'message', 'role': 'assistant', 'model': 'claude-sonnet-4-6',
            'content': [], 'usage': usage, 'stop_reason': None,
        })
        if invoke:
            tool = 'bash' if self.server.host == 'pi' else 'Bash'
            block = {'type': 'tool_use', 'id': 'toolu_test', 'name': tool, 'input': {}}
            delta = {'type': 'input_json_delta', 'partial_json': json.dumps({'command': self.server.command})}
        else:
            block = {'type': 'text', 'text': ''}
            delta = {'type': 'text_delta', 'text': 'Finished'}
        self.event('content_block_start', index=0, content_block=block)
        self.event('content_block_delta', index=0, delta=delta)
        self.event('content_block_stop', index=0)
        self.event('message_delta', delta={'stop_reason': 'tool_use' if invoke else 'end_turn'}, usage=usage)
        self.event('message_stop')

    def openai_events(self, invoke):
        self.event('response.created', response={'id': 'resp_test'})
        if invoke:
            args = json.dumps({'cmd': self.server.command, 'login': False, 'yield_time_ms': 10000})
            item = {'type': 'function_call', 'name': 'exec_command', 'call_id': 'call_test', 'arguments': args}
        else:
            content = [{'type': 'output_text', 'text': 'Finished'}]
            item = {'type': 'message', 'role': 'assistant', 'content': content}
        self.event('response.output_item.done', item=item, output_index=0)
        self.event('response.completed', response={'id': 'resp_test', 'output': [item], 'status': 'completed'})


def test(root, server):
    host_dir = root / 'config'
    records = root / 'records'
    pi = host_dir / '.pi/agent'
    codex = host_dir / '.codex'
    claude = host_dir / '.claude'
    for folder in (records, pi, codex, claude, root / 'tmp'):
        folder.mkdir(parents=True)
    packages = shutil.copytree(DIST, root / 'packages')
    package = packages / 'pi'
    bin_dir = root / 'bin'
    uv = dict(os.environ, UV_TOOL_DIR=str(root / 'tools'), UV_TOOL_BIN_DIR=str(bin_dir), UV_CACHE_DIR=str(root / 'cache'))
    cmd = ['uv', 'tool', 'install', '--python', '3.13', '-c', package / 'constraints.txt', *package.glob('*.whl')]
    if wh := os.getenv('MREA_WHEELHOUSE'):
        cmd.extend(['--offline', '--no-index', '--find-links', wh])
    subprocess.run(cmd, env=uv, cwd=root, check=True)
    url = f'http://127.0.0.1:{server.server_port}'
    env = {
        'HOME': str(host_dir), 'TMPDIR': str(root / 'tmp'), 'PATH': f"{bin_dir}:{os.environ['PATH']}",
        'LANG': 'C.UTF-8', 'SHELL': '/bin/bash', 'OPENBLAS_NUM_THREADS': '1', 'PI_OFFLINE': '1',
        'PI_CODING_AGENT_DIR': str(pi), 'CODEX_HOME': str(codex), 'CLAUDE_CONFIG_DIR': str(claude),
        'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC': '1', 'ANTHROPIC_BASE_URL': url, 'ANTHROPIC_API_KEY': 'fixture',
    }
    fixture = {'baseUrl': url, 'api': 'anthropic-messages', 'apiKey': 'fixture', 'models': [{'id': 'test'}]}
    (pi / 'models.json').write_text(json.dumps({'providers': {'fixture': fixture}}))
    (codex / 'config.toml').write_text(f'''model_provider = "fixture"
model = "gpt-5.4"
[model_providers.fixture]
name = "fixture"
base_url = "{url}/v1"
wire_api = "responses"
''')

    def run(*args):
        subprocess.run(args, env=env, cwd=root, stdin=subprocess.DEVNULL, check=True, timeout=60)

    for host in ('pi', 'codex', 'claude'):
        run(host, '--version')
    run('pi', 'install', package)
    run('codex', 'plugin', 'marketplace', 'add', packages / 'codex')
    run('codex', 'plugin', 'add', 'mrea@mrea-local')
    run('claude', 'plugin', 'marketplace', 'add', packages / 'claude')
    run('claude', 'plugin', 'install', 'mrea@mrea-local')

    def session(host, *write):
        server.host, server.sent, server.done = host, False, False
        prefix = shlex.join(['env', f'MREA_HOME={records}', f'MREA_ACTOR={host}', str(bin_dir / 'mrea'), '--json'])
        actions = ['set -o pipefail']
        if write:
            actions.append(f'{prefix} put {shlex.join(write)} | tee put.json')
        target = original or '''"$(python3 -c 'import json; print(json.load(open("put.json"))["id"])')"'''
        actions.extend([f'{prefix} find window | tee find.json', f'{prefix} show {target} | tee show.json'])
        for name in ('put', 'show', 'find'):
            (root / f'{name}.json').unlink(missing_ok=True)
        server.command = ' && '.join(actions)
        if host == 'pi':
            run('pi', '--no-session', '--model', 'fixture/test', '-p', '/skill:mrea verify window')
        elif host == 'codex':
            run('codex', 'exec', '--ephemeral', '--skip-git-repo-check', '--sandbox', 'workspace-write', '$mrea:mrea verify window')
        else:
            run('claude', '-p', '/mrea:mrea verify window', '--allowedTools', 'Bash', '--no-session-persistence')
        assert server.sent and server.done, host
        shown = json.loads((root / 'show.json').read_text())
        assert shown['text'] == 'window 41-56' and shown['rev'] == 1
        assert json.loads((root / 'find.json').read_text())['notes'][0]['id'] == shown['id']
        if not write:
            assert {(e['rel'], e['src']['id'], e['dst']['rev']) for e in shown['incoming']} == {
                ('from', question[:-2], 1), ('based_on', judgment[:-2], 1)}
            return
        note = json.loads((root / 'put.json').read_text())
        print(note, flush=True)
        assert note['home'] == str(records) and note['by'] == host and note['created_store'] == (host == 'pi')
        if host == 'claude':
            assert {'rel': 'about', 'dst': question} in note['links']
        return f"{note['id']}@{note['rev']}"

    original = None
    original = session('pi', 'observation', 'window 41-56')
    question = session('codex', 'question', 'fixed?', '--from', original)
    judgment = session('claude', 'judgment', 'inconclusive', '--about', question, '--based-on', original)
    session('pi')
    run('pi', 'remove', package)
    session('codex')
    session('claude')
    run('env', f'MREA_HOME={records}', 'MREA_ACTOR=reader', 'mrea', 'show', original)
    print('Host handoff passed')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory, ThreadingHTTPServer(('127.0.0.1', 0), Model) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        test(Path(directory), server)
