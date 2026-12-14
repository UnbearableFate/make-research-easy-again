import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest


def test_two_plans_and_snapshots(project):
    p = project
    file = p.root / 'plan.md'
    file.write_text('事前判据：误差比不高于 0.80。')
    a = p.put('plan', '检验低秩候选', '--file', file.name, '--file', file.name)
    b = p.put('plan', '降低训练成本')
    q = p.put('question', '32 个方向够用吗？', '--from', a)
    o = p.put('observation', '六格都优于随机，零格达到 0.80', '--about', q)
    q2 = p.put('question', '更多方向的收益值得额外成本吗？', '--from', o, '--from', b)
    j = p.put('judgment', '停止这个候选，不能据此排除所有低秩方法', '--about', q, '--based-on', o)
    r = p('show', o, by='')
    assert {(e['rel'], e['src']['id']) for e in r['incoming']} == {('from', q2[:-2]), ('based_on', j[:-2])}
    assert r['outgoing'][0]['dst']['id'] == q[:-2] and r['outgoing'][0]['rel'] == 'about'
    assert len(p('find', '低秩')['notes']) == 2
    assert p('find', '--kind', 'question', '--from', o[:-2])['notes'][0]['id'] == q2[:-2]
    assert p('find', '--source', 'plan.md')['notes'][0]['id'] == a[:-2]
    file.write_text('changed')
    file.rename(p.root / 'moved')
    snapshot, = p('show', a)['files']
    assert '0.80' in snapshot['content']
    obj = Path(snapshot['path'])
    obj.write_text('bad')
    assert 'Corrupt attachment' in p('show', a)['files'][0]['error']
    obj.unlink()
    assert str(obj) in p('show', a)['files'][0]['error']
    assert p('show', b)['text'] == '降低训练成本'
    other = p.root / 'other'
    other.mkdir()
    p('put', 'plan', 'elsewhere', home=other)
    assert not p('find', '低秩', home=other)['notes']


def test_english_output_preserves_multilingual_evidence(project):
    p = project
    original = '第 41 步：ピーク Δ = 0.3\n'
    path = p.root / '原文.md'
    path.write_text(original)
    note = p.put('observation', 'Peak at step 41', '--file', path)
    question = p.put('question', '峰值是否重复？', '--from', note)
    assert p('find', '峰值')['notes'][0]['text'] == '峰值是否重复？'
    assert p('find', 'Peak')['notes'][0]['text'] == 'Peak at step 41'
    assert p('show', note)['files'][0]['content'] == original
    shown = subprocess.check_output([Path(sys.executable).with_name('mrea'), 'show', note],
                                    env=dict(os.environ, MREA_HOME=str(p.home)), text=True)
    assert f'Attachment: {path}' in shown and original in shown
    assert f'Link: {question}' in shown and '峰值是否重复？' in shown
    assert 'references across revisions' in shown


def test_attachment_changes_and_missing_target(project):
    p = project
    path = p.root / 'output'
    path.write_bytes(b'original')
    first = p.put('plan', 'A', '--file', path)
    path.write_bytes(b'new')
    p('put', first, '--file', path, '--about', 'missing', fail=True)
    assert len(list((p.home / 'store/objects').iterdir())) == 1
    second = p.put(first, '--file', path)
    assert [x['content'] for x in p('show', second)['files']] == ['original', 'new']
    path.write_bytes(b'x' * (4 * 1024 * 1024 + 1))
    assert 'manifest' in p('put', second, '--file', path, fail=True)
    cleared = p('put', second, '--clear', 'files')
    assert not cleared['files'] and len(cleared['changes']['removed']) == 2
    assert p('show', first)['files'][0]['content'] == 'original'


def test_store_guards(project):
    p = project
    for home in ('relative', p.root / 'missing', p.root):
        p('put', 'plan', 'x', home=home, fail=True)
    p('find', fail=True)
    p('put', 'plan', 'x', by='  ', fail=True)
    p('put', 'plan', 'x', '--from', 'missing', fail=True)
    assert not list(p.home.iterdir()) and not (p.root / 'missing').exists()
    sources = p.home / 'sources.toml'
    sources.write_text('')
    n = p('put', 'plan', 'x')
    assert n['created_store'] and n['rev'] == 1
    store = p.home / 'store'
    for version in ('2', 'invalid'):
        (store / 'schema').write_text(version)
        before = {f.name: f.read_bytes() for f in store.iterdir()}
        error = p('put', 'plan', 'x', '--file', sources, fail=True)
        assert version in error and '1' in error
        p('show', n['id'], fail=True)
        assert {f.name: f.read_bytes() for f in store.iterdir()} == before
    (store / 'schema').write_text('1')
    (store / 'graph').write_bytes(b'broken')
    p('put', 'plan', 'bad', '--file', sources, fail=True)
    assert not (store / 'objects').exists() and (store / 'graph').read_bytes() == b'broken'


def test_edit_conflict_clear_and_rollback(project):
    p = project
    a = p.put('observation', 'A')
    b = p.put('observation', 'B')
    j = p.put('judgment', 'J', '--based-on', a)
    p('put', j[:-2], '裸 ID', fail=True)
    assert 'missing' in p('put', j, '--based-on', b, '--about', 'missing', fail=True)
    assert not p('show', b)['incoming']
    result = p('put', j, 'J2', '--based-on', b[:-2], '--based-on', a)
    assert {e['dst'] for e in result['links']} == {a, b}
    assert result['changes']['added'] == [{'dst': b, 'rel': 'based_on'}]
    assert 'J2' in p('put', j, 'stale', fail=True)
    updated = p('put', j[:-1] + '2', '--clear', 'based-on', '--based-on', b)
    assert updated['changes']['removed'][0]['dst'] == a
    assert all(e['historical'] for e in p('show', a)['incoming'])
    assert len(p('find', '--kind', 'judgment')['notes']) == 1


def test_withdraw_restore(project):
    p = project
    a = p.put('observation', 'A')
    j = p.put('judgment', 'J', '--based-on', a)
    q = p.put('question', 'Q', '--from', a)
    withdrawn = p.put(a, '--withdraw', '输入文件错位')
    def human():
        return subprocess.check_output([Path(sys.executable).with_name('mrea'), 'find', '--kind', 'judgment'],
                                       env=dict(os.environ, MREA_HOME=str(p.home)), text=True)
    assert 'review needed: 输入文件错位' in human()
    assert 'review needed' in p('show', j)['warnings'][0]
    warning, = p('show', q)['warnings']
    assert 'inspiration' in warning and 'review needed' not in warning
    assert p('show', a)['current_withdrawal'] == '输入文件错位'
    revised = p.put(withdrawn, '修正')
    assert p('show', revised)['withdrawn_reason']
    p.put(revised, '--restore')
    assert not p('show', j)['warnings'] and 'review needed' not in human()
    assert p('show', a)['history'][-1]['restored']
    p.put(q, '--withdraw', '重复')
    from_edges = [e for e in p('show', a)['incoming'] if e['rel'] == 'from']
    assert from_edges and all(e['historical'] for e in from_edges)
    assert [bool(n.get('withdrawn_reason')) for n in p('show', a)['history']] == [False, True, True, False]


def test_kill_during_first_write(project):
    code = '''
import os, sys, signal
from pathlib import Path
from mrea.store import transaction
with transaction(Path(sys.argv[1]), True) as (g, created):
    assert created
    g.tx.create_node(labels=['Note'], properties={'id':'incomplete'})
    os.kill(os.getpid(), signal.SIGKILL)
'''
    proc = subprocess.run([sys.executable, '-c', code, project.home], check=False)
    assert proc.returncode == -signal.SIGKILL
    assert not list(project.home.iterdir())
    assert project('put', 'plan', 'retry')['created_store']


def test_race(project):
    project.race({'E': project.root, 'F': project.root})


@pytest.mark.parametrize('interrupt', [False, True])
def test_abort(project, interrupt):
    p = project
    a = p.put('observation', 'A')
    p.put('question', 'committed', '--from', a)
    code = '''
import os, sys, signal
from pathlib import Path
from mrea.store import transaction
with transaction(Path(sys.argv[1]), True) as (g, _):
    n = g.tx.create_node(labels=['Note'], properties={'id':'uncommitted'})
    g.tx.create_edge(n.id, g.resolve(sys.argv[2]), 'about')
    if sys.argv[3] == 'True':
        os.kill(os.getpid(), signal.SIGKILL)
    raise ValueError('abort')
'''
    proc = subprocess.run([sys.executable, '-c', code, p.home, a, str(interrupt)], capture_output=True, check=False)
    assert proc.returncode == (-signal.SIGKILL if interrupt else 1)
    if not interrupt:
        assert b'ValueError: abort' in proc.stderr
    assert len(p('find')['notes']) == 2
    assert [e['rel'] for e in p('show', a)['incoming']] == ['from']
    p.put(a, 'can still write')
