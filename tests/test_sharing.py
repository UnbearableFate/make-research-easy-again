import subprocess
from pathlib import Path

import pytest


def git(cwd, *args):
    return subprocess.check_output(['git', '-C', cwd, *args], text=True).strip()


def commit(tree, name, text):
    (tree / name).write_text(text)
    git(tree, 'add', name)
    git(tree, 'commit', '-qm', name)
    return git(tree, 'rev-parse', 'HEAD')


@pytest.fixture
def team(project):
    main, e, f = [project.root / d for d in ('main', 'e', 'f')]
    (main / 'docs').mkdir(parents=True)
    git(main, 'init', '-q', '-b', 'main')
    git(main, 'config', 'user.name', 'test')
    git(main, 'config', 'user.email', 'test@example.org')
    commit(main, 'docs/resources.tsv', '2\t50 node-h')
    for tree in (e, f):
        git(main, 'worktree', 'add', '-qb', 'research/' + tree.name, str(tree))
    commit(main, 'docs/resources.tsv', 'scheduler\t50 node-h')
    commit(main, 'docs/a.md', '# 原生轨迹 T，seed 0\n第 41–64 步，第 5 层峰值专家连续 24 步都是 30 号；其他层不一定固定。没有门权或输出贡献数据。')
    commit(e, 'docs/e.md', '第 44 步停止，候选没启动。峰值专家覆盖率高，是否承担共享功能？')
    commit(f, 'docs/f.md', '第 41–56 步过载。只有峰值，没有身份。热点固定还是轮换？')
    commit(f, 'hidden.md', '范围之外')
    (project.home / 'sources.toml').write_text(f'''repo = "{main}"
authority = "main:docs/resources.tsv"
[read]
A = ["main:docs/a.md"]
E = ["research/e:docs/e.md", "research/e:missing.md"]
F = ["research/f:docs/"]
''')
    return main, e, f


def state(tree):
    index = Path(git(tree, 'rev-parse', '--absolute-git-dir')) / 'index'
    return (git(tree, 'rev-parse', 'HEAD'), index.stat().st_mtime_ns, index.read_bytes(),
            {p: p.read_bytes() for p in (tree / 'docs').iterdir()})


def test_files_and_authority(project, team):
    a, e, f = team
    assert '30 号' in git(f, 'grep', '峰值', 'main', 'research/e', '--', 'docs/')
    assert '第 44 步' in git(f, 'show', 'research/e:docs/e.md')
    def search(word):
        before = list(map(state, team))
        r = project('find', '--files', word, cwd=f, by='F')
        assert list(map(state, team)) == before
        return r
    r = search('峰值')
    assert {m['by'] for m in r['matches']} == {'A', 'E', 'F'}
    assert r['matches'][0]['heading'].startswith('# 原生') and r['matches'][0]['line'] == 2
    assert r['authority']['content'] == 'scheduler\t50 node-h'
    assert r['authority']['commit'] == r['scopes'][0]['commit']
    assert (e / 'docs/resources.tsv').read_text().startswith('2')
    assert r['authority']['status'] == 'Register matches the commit'
    assert 'does not grant new authorization' in r['authority']['notice']
    assert not (project.home / 'store').exists()
    commit(f, 'docs/more.md', '新峰值')
    commit(f, 'docs/skip.txt', '峰值')
    (f / 'docs/more.md').write_text('未提交')
    assert len(search('峰值')['matches']) == 4
    r = search('范围之外')
    assert not r['matches'] and 'in the searched files' in r['notice'] and r['scopes'][2]['errors']
    reg = a / 'docs/resources.tsv'
    reg.write_text('dirty')
    assert 'unverified' in search('missing')['authority']['status']
    git(a, 'add', 'docs/resources.tsv')
    reg.write_text('scheduler\t50 node-h')
    assert 'unverified' in search('missing')['authority']['status']
    git(a, 'branch', 'unseen')
    config = project.home / 'sources.toml'
    config.write_text(config.read_text().replace('main:', 'unseen:'))
    assert 'unverified' in search('峰值')['authority']['status']
    config.write_text(config.read_text().replace('unseen:', 'gone:'))
    auth = search('峰值')['authority']
    assert auth['error'] and 'content' not in auth and 'unverified' in auth['status']


@pytest.mark.parametrize('late', [False, True])
def test_common_sources(project, team, late):
    p = project
    a, e, f = team
    t = p.put('observation', '原生轨迹 T，seed 0', by='A')
    unrelated = p.put('observation', '另一条轨迹，seed 0', by='A')
    oa = p.put('observation', '第 41–64 步', '--git', 'main:docs/a.md', '--from', t, by='A', cwd=a)
    oe = p.put('observation', '第 44 步停止', '--git', 'research/e:docs/e.md', *([] if late else ['--from', t]), by='E', cwd=e)
    of = p.put('observation', '第 41–56 步', '--git', 'research/f:docs/f.md', '--from', t, by='F', cwd=f)
    qe = p.put('question', '高覆盖是否等于有功能？', '--from', oe, by='E')
    qf = p.put('question', '是否固定？', '--from', of, by='F')
    j = p.put('judgment', '特定层部分回答 F；计数不足以回答 E，不是两次复现', '--about', qf, '--about', qe,
              '--based-on', oa, '--based-on', oe, '--based-on', of, by='A')
    if late:
        oe2 = p.put(oe, '--from', t, by='E')
    commit(a, 'docs/a.md', 'replaced')
    assert '30 号' in p('show', oa)['files'][0]['content']
    assert p('show', qf)['outgoing'][0]['dst']['id'] == of[:-2]
    assert p('show', of)['outgoing'][0]['dst']['id'] == t[:-2]
    assert {x['src']['by'] for x in p('show', t)['incoming']} == {'A', 'E', 'F'}
    result = p('show', j)
    assert set(result['sources']) == {t[:-2]} and unrelated[:-2] not in str(result)
    assert {edge['dst']['rev'] for edge in result['outgoing']} == {1}
    paths = result['sources'][t[:-2]]
    assert {x['via'] for x in paths} == {oa, oe2 if late else oe, of}
    assert {x['status'] for x in paths if x['cited'] == oe} == {'source added later' if late else 'original source'}
    p.put(t, '--withdraw', '轨迹有误', by='A')
    warnings = p('show', j)['warnings']
    assert len(warnings) == 3 and all(t in w and '轨迹有误' in w and 'review needed' in w for w in warnings)
    assert 'review needed' in p('show', oe[:-2])['warnings'][0]
    p.put(oe2 if late else oe, '--clear', 'from', by='E')
    r = p('show', j)
    assert len(r['warnings']) == (2 if late else 3)
    assert {x['status'] for x in r['sources'][t[:-2]] if x['cited'] == oe} == {'historical' if late else 'original source'}


def test_subdirectory_cannot_shadow_committed_registration(project, team):
    main = team[0]
    nested = main / 'exp'
    (nested / 'docs').mkdir(parents=True)
    commit(main, 'exp/docs/resources.tsv', '2')
    (main / 'docs/resources.tsv').write_text('2')
    spec = 'main:docs/resources.tsv'
    (project.home / 'sources.toml').write_text(f'authority = "{spec}"')
    auth = project('find', '--files', cwd=nested)['authority']
    assert 'unverified' in auth['status'] and 'scheduler' in auth['content']
    n = project.put('plan', 'check', '--git', spec, cwd=nested)
    assert 'scheduler' in project('show', n)['files'][0]['content']


def test_source_kept_by_revision(project):
    p = project
    source = p.put('observation', 'raw')
    o = p.put('observation', 'O', '--from', source)
    j = p.put('judgment', 'J', '--based-on', o)
    p.put(o, 'clarified')
    p.put(source, '--withdraw', 'data error')
    r = p('show', j)
    assert [x['status'] for x in r['sources'][source[:-2]]] == ['original source', 'retained original source']
    assert len(r['warnings']) == 1


def test_inherited_supplement_not_lost(project):
    p = project
    raw = p.put('observation', 'raw')
    o = p.put('observation', 'window')
    j = p.put('judgment', 'original', '--based-on', o)
    v2 = p.put(o, '--from', raw)
    v3 = p.put(v2, 'more detail')
    p.put(raw, '--withdraw', 'wrong source')
    shown = p('show', j)
    assert {x['via'] for x in shown['sources'][raw[:-2]] if x['status'] == 'source added later'} == {v2, v3}
    assert len(shown['warnings']) == 1
    assert v3 in p('show', o)['warnings'][0]


def test_worktree_race(project, team):
    project.race({'E': team[1], 'F': team[2]})
