"""Immutable Note versions with native, version-pinned edges."""

from datetime import UTC, datetime
from functools import cache
from uuid import uuid4

from .files import save

FIELDS = ('id', 'rev', 'kind', 'text', 'files', 'by', 'at', 'withdrawn_reason')


def ref(note):
    return f"{note['id']}@{note['rev']}"


def difference(before, after):
    return {k: [before.get(k), after.get(k)] for k in before.keys() | after.keys() if before.get(k) != after.get(k)}


class Graph:
    def __init__(self, tx, root):
        self.tx = tx
        self.root = root
        # Keep lookup caches local to this transaction, never across CLI calls.
        self.note = cache(self.note)
        self.versions = cache(self.versions)
        self.links = cache(self.links)

    def note(self, node):
        values = {k: self.tx.get_property(node, k) for k in FIELDS}
        if values['withdrawn_reason'] is None:
            del values['withdrawn_reason']
        if None in values.values():
            raise ValueError(f'Corrupt note: node {node} is missing required fields')
        return values

    def versions(self, uid):
        limit = 32
        while True:
            keys = self.tx.find_nodes_by_label_property('Note', 'id', uid, limit=limit)
            if len(keys) < limit:
                break
            limit *= 2
        keys.sort(key=lambda n: self.note(n)['rev'])
        if any(self.note(n)['rev'] != i for i, n in enumerate(keys, 1)):
            raise ValueError(f'Incomplete revision history for {uid}')
        return keys

    def resolve(self, target):
        uid, sep, rev = target.partition('@')
        versions = self.versions(uid)
        if versions and not sep:
            return versions[-1]
        if sep and rev.isdecimal() and 1 <= int(rev) <= len(versions):
            return versions[int(rev) - 1]
        raise ValueError('Note not found: ' + target)

    def links(self, node):
        return [(e.edge_type, e.target_id) for e in self.tx.get_outgoing_edges(node)]

    def describe(self, links):
        return [{'rel': r, 'dst': ref(self.note(n))} for r, n in links]

    def snapshot(self, node):
        return dict(self.note(node), links=self.describe(self.links(node)))

    def put(self, args, actor, additions, attachments):
        if '@' in args.target:
            prev = self.resolve(args.target)
            old = self.note(prev)
            current = self.resolve(old['id'])
            if prev != current:
                diff = difference(self.snapshot(prev), self.snapshot(current))
                raise ValueError(f"Revision conflict: current revision is {ref(self.note(current))}; differences: {diff}")
            previous = self.links(prev)
        else:
            if not args.text or args.clear or args.restore or args.withdraw is not None:
                raise ValueError('New notes require text. Only existing notes can be cleared, withdrawn, or restored')
            old = {'id': uuid4().hex, 'rev': 0, 'kind': args.target, 'files': []}
            previous = []

        note = dict(old, rev=old['rev'] + 1, by=actor, at=datetime.now(UTC).isoformat())
        if args.text is not None:
            note['text'] = args.text
        if args.withdraw is not None:
            if not args.withdraw.strip():
                raise ValueError('Provide a reason for withdrawal')
            note['withdrawn_reason'] = args.withdraw
        if args.restore and not note.pop('withdrawn_reason', None):
            raise ValueError('This note has not been withdrawn')

        clear = {s.replace('-', '_') for s in args.clear}
        links = [link for link in previous if link[0] not in clear]
        for rel, target in additions:
            link = rel, self.resolve(target)
            if link not in links:
                links.append(link)
        note['files'] = [] if 'files' in clear else old['files'].copy()
        for source, data in attachments:
            file = save(self.root / 'objects', source, data)
            if file not in note['files']:
                note['files'].append(file)

        node = self.tx.create_node(labels=['Note'], properties=note)
        for rel, target in links:
            self.tx.create_edge(node.id, target, rel)
        before = old['files'] + self.describe(previous)
        after = note['files'] + self.describe(links)
        changes = {
            'added': [x for x in after if x not in before],
            'removed': [x for x in before if x not in after],
        }
        return dict(note, links=self.describe(links), changes=changes)

    def summary(self, node):
        note = self.note(node)
        current = self.note(self.resolve(note['id']))
        result = dict(note, current_rev=current['rev'])
        if 'withdrawn_reason' in current:
            result['current_withdrawal'] = current['withdrawn_reason']
        return result

    def edge(self, src, rel, dst):
        source = self.summary(src)
        return {
            'src': source, 'rel': rel, 'dst': self.summary(dst),
            'historical': source['rev'] != source['current_rev'] or 'current_withdrawal' in source,
        }

    def evidence(self, node):
        """Keep the cited version even if later revisions replace or remove its source."""
        paths, warnings = {}, []
        for rel, dst in self.links(node):
            target = self.summary(dst)
            if 'current_withdrawal' in target:
                why = target['current_withdrawal']
                if rel == 'based_on' or (rel == 'from' and self.note(node)['kind'] == 'observation'):
                    warnings.append(f'{rel} → {ref(target)} withdrawn; review needed: {why}')
                elif rel == 'from':
                    warnings.append(f'Source of inspiration {ref(target)} withdrawn: {why}')
            if rel != 'based_on' or target['kind'] != 'observation':
                continue
            versions = self.versions(target['id'])
            latest = versions[-1]
            for via in versions:
                for relation, src in self.links(via):
                    if relation != 'from':
                        continue
                    source = self.summary(src)
                    status = 'historical'
                    relevant = via == dst
                    if via == dst:
                        status = 'original source'
                    elif self.note(via)['rev'] > target['rev'] and (relation, src) in self.links(latest):
                        original = (relation, src) in self.links(dst)
                        status = 'retained original source' if original else 'source added later'
                        relevant = via == latest and not original
                    path = {
                        'cited': ref(target), 'via': ref(self.note(via)),
                        'source': source, 'status': status,
                    }
                    paths.setdefault(source['id'], []).append(path)
                    if relevant and 'current_withdrawal' in source:
                        warnings.append(f"{status} {path['via']} → {ref(source)} withdrawn; "
                                        f"review needed: {source['current_withdrawal']}")
        # Reading an old observation directly should not hide a later, invalid source.
        if self.note(node)['kind'] == 'observation':
            latest = self.resolve(self.note(node)['id'])
            for relation, src in self.links(latest):
                if relation == 'from' and (relation, src) not in self.links(node):
                    source = self.summary(src)
                    if 'current_withdrawal' in source:
                        warnings.append(f"source added later {ref(self.note(latest))} → {ref(source)} withdrawn; "
                                        f"review needed: {source['current_withdrawal']}")
        return paths, warnings

    def show(self, target):
        node = self.resolve(target)
        result = self.summary(node)
        versions = self.versions(result['id'])
        targets = versions
        if '@' in target:
            targets = [node]
            result['notice'] = f"Run mrea show {result['id']} to see references across revisions"
        result['history'] = []
        withdrawn = False
        for v in versions:
            entry = self.note(v).copy()
            if withdrawn and 'withdrawn_reason' not in entry:
                entry['restored'] = True
            withdrawn = 'withdrawn_reason' in entry
            result['history'].append(entry)
        result['outgoing'] = [self.edge(node, r, n) for r, n in self.links(node)]
        result['incoming'] = [self.edge(e.source_id, e.edge_type, dst) for dst in targets
                              for e in self.tx.get_incoming_edges(dst)]
        result['sources'], result['warnings'] = self.evidence(node)
        return result

    def find(self, args):
        latest = {}
        for n in self.tx.get_nodes_by_label('Note'):
            note = self.note(n)
            uid = note['id']
            if uid not in latest or note['rev'] > self.note(latest[uid])['rev']:
                latest[uid] = n
        results = []
        for n in latest.values():
            note = self.note(n)
            if args.keyword not in note['text'] or (args.kind and args.kind != note['kind']):
                continue
            if args.by and args.by != note['by']:
                continue
            item = self.snapshot(n)
            if args.source:
                origins = [e['dst'] for e in item['links'] if e['rel'] == 'from']
                if not (any(args.source in (x, x.split('@')[0]) for x in origins)
                        or any(args.source in f['source'] for f in note['files'])):
                    continue
            item['warnings'] = self.evidence(n)[1]
            results.append(item)
        return {'notes': sorted(results, key=lambda n: n['at'], reverse=True)}
