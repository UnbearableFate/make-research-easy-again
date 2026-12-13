"""Compact human views; --json retains the structured data."""


def line(note):
    text = f"{note['id']}@{note['rev']} {note['by']} {note['at']} [{note['kind']}] {note['text']}"
    if note.get('restored'):
        text += ' [恢复]'
    if note.get('withdrawn_reason'):
        text += ' [该版撤回: ' + note['withdrawn_reason'] + ']'
    if note.get('current_withdrawal'):
        text += ' [当前已撤回: ' + note['current_withdrawal'] + ']'
    return text


def render(data):
    print('库:', data['home'])
    if 'scopes' in data:
        for scope in data['scopes']:
            print(scope['by'], scope['spec'], scope.get('commit') or '未知', '已查:', *scope['checked'])
            for error in scope['errors']:
                print('  不可读:', error)
        for hit in data['matches']:
            print(hit['by'], hit['source'], hit['line'], hit['heading'], hit['text'])
        if 'authority' in data:
            auth = data['authority']
            print('登记:', auth['spec'], auth.get('commit') or '未知', auth['status'], auth['notice'])
            print(auth.get('content', '原文未知'), auth.get('error', ''))
    elif 'notes' in data:
        for note in data['notes']:
            print(line(note), *note['links'], *(f['source'] for f in note['files']))
            for warning in note['warnings']:
                print('注意:', warning)
    else:
        print(line(data))
        if 'created_store' in data:
            print('新建库:', data['created_store'], '当前关联:', *data['links'])
            for key, changes in data['changes'].items():
                if changes:
                    print(key, *changes)
        for file in data['files']:
            print('附件:', file['source'], file.get('path', file['object']))
            print(file.get('error', file.get('content', '')))
        for key in ('outgoing', 'incoming'):
            for edge in data.get(key, []):
                print('历史' if edge['historical'] else '关联', line(edge['src']), '—', edge['rel'], '→', line(edge['dst']))
        for source, paths in data.get('sources', {}).items():
            print('来源:', source)
            for path in paths:
                print(' ', path['status'], '引用', path['cited'], '路径', path['via'], '→', line(path['source']))
        for note in data.get('history', []):
            print('版本:', line(note))
        for warning in data.get('warnings', []):
            print('注意:', warning)
    if 'notice' in data:
        print(data['notice'])
