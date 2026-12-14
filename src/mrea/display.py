"""Compact human views; --json retains the structured data."""


def line(note):
    text = f"{note['id']}@{note['rev']} {note['by']} {note['at']} [{note['kind']}] {note['text']}"
    if note.get('restored'):
        text += ' [restored]'
    if note.get('withdrawn_reason'):
        text += ' [withdrawn at this revision: ' + note['withdrawn_reason'] + ']'
    if note.get('current_withdrawal'):
        text += ' [currently withdrawn: ' + note['current_withdrawal'] + ']'
    return text


def render(data):
    print('Store:', data['home'])
    if 'scopes' in data:
        for scope in data['scopes']:
            print(scope['by'], scope['spec'], scope.get('commit') or 'unknown', 'Checked:', *scope['checked'])
            for error in scope['errors']:
                print('  Unreadable:', error)
        for hit in data['matches']:
            print(hit['by'], hit['source'], hit['line'], hit['heading'], hit['text'])
        if 'authority' in data:
            auth = data['authority']
            print('Register:', auth['spec'], auth.get('commit') or 'unknown', auth['status'], auth['notice'])
            print(auth.get('content', 'Register content unavailable'), auth.get('error', ''))
    elif 'notes' in data:
        for note in data['notes']:
            print(line(note), *note['links'], *(f['source'] for f in note['files']))
            for warning in note['warnings']:
                print('Warning:', warning)
    else:
        print(line(data))
        if 'created_store' in data:
            print('Created store:', data['created_store'], 'Current links:', *data['links'])
            for key, changes in data['changes'].items():
                if changes:
                    print(key, *changes)
        for file in data['files']:
            print('Attachment:', file['source'], file.get('path', file['object']))
            print(file.get('error', file.get('content', '')))
        for key in ('outgoing', 'incoming'):
            for edge in data.get(key, []):
                print('Historical link:' if edge['historical'] else 'Link:',
                      line(edge['src']), '—', edge['rel'], '→', line(edge['dst']))
        for source, paths in data.get('sources', {}).items():
            print('Source:', source)
            for path in paths:
                print(' ', path['status'], 'cited', path['cited'], 'via', path['via'], '→', line(path['source']))
        for note in data.get('history', []):
            print('Revision:', line(note))
        for warning in data.get('warnings', []):
            print('Warning:', warning)
    if 'notice' in data:
        print(data['notice'])
