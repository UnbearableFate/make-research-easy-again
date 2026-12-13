import pytest


def test_snapshot_release_is_per_consumer(project):
    p = project
    deps = p.root / 'dependencies.md'
    deps.write_text('seed 0 step 1280')
    s = p.put('observation', '1280 快照', '--file', deps, by='E')
    p.put('plan', 'F → E：申请保留至验证完成，等我明确释放。尚未确认。', '--about', s, by='F')
    request, = p('show', s[:-2], by='E')['incoming']
    assert request['src']['by'] == 'F' and '尚未确认' in request['src']['text']
    deps.write_text('seed 0 step 1280: F、E-LM 仍在用')
    p.put('observation', '登记两方依赖', '--file', deps, '--about', s, by='E')
    p.put('observation', 'F 仅释放自己的依赖', '--about', s, by='F')
    p.put(s, '1280 快照（说明已修订）', by='E')
    deps.unlink()
    current, = p('find', '快照', by='')['notes']
    assert current['rev'] == 2
    edges = p('show', current['id'], by='')['incoming']
    assert len(edges) == 3 and all(x['dst']['rev'] == 1 and not x['historical'] for x in edges)
    assert not p('show', current['id'] + '@2')['incoming']
    assert any(e['src']['by'] == 'F' and '仅释放' in e['src']['text'] for e in edges)
    entry, = [e['src'] for e in edges if e['src']['by'] == 'E']
    assert 'E-LM' in p('show', entry['id'])['files'][0]['content']
    assert p('show', current['id'])['files'][0]['content'] == 'seed 0 step 1280'


@pytest.mark.parametrize('success', [False, True])
def test_reuse_is_not_a_second_run(project, success):
    p = project
    x = p.put('plan', '共同实验配置 C，seed 0 和 seed 1', by='F')
    p.put('plan', 'B → F：我先跑 seed 0，尚未提交。不含 seed 1。', '--about', x, by='B')
    proposal, = p('show', x)['incoming']
    assert proposal['src']['kind'] == 'plan' and '尚未提交' in proposal['src']['text']
    p.put('judgment', '配置一致，决定复用 seed 0，seed 1 保持原计划', '--about', x, by='F')
    if success:
        log = p.root / 'raw.txt'
        log.write_text('C seed 0 score 12')
        o = p.put('observation', 'seed 0 完成', '--file', log, '--about', x, by='B')
        p.put('judgment', '采用 B 的 seed 0 结果', '--about', x, '--based-on', o, by='F')
    else:
        p.put('observation', 'seed 0 失败：输入错位，请 F 重评', '--about', x, by='B')
    found, = p('find', '共同实验', by='')['notes']
    notes = [edge['src'] for edge in p('show', found['id'], by='')['incoming']]
    assert any(n['by'] == 'F' and 'seed 1 保持原计划' in n['text'] for n in notes)
    result, = [n for n in notes if n['kind'] == 'observation']
    assert result['by'] == 'B'
    if success:
        adoption, = [n for n in notes if '采用' in n['text']]
        edge, = [e for e in p('show', adoption['id'])['outgoing'] if e['rel'] == 'based_on']
        assert edge['dst']['id'] == result['id'] and edge['dst']['rev'] == 1
        assert 'score 12' in p('show', result['id'])['files'][0]['content']
    else:
        assert '输入错位' in result['text'] and len(notes) == 3
