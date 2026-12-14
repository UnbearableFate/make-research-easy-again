import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from . import files
from .sources import Sources

KINDS = ('plan', 'question', 'observation', 'judgment')
RELATIONS = ('about', 'based_on', 'from')


def parser():
    p = argparse.ArgumentParser(
        prog='mrea', allow_abbrev=False,
        description='Shared research notes. Set MREA_HOME to the absolute path of an existing directory. '
                    'Writes also require MREA_ACTOR.',
    )
    p.add_argument('--json', action='store_true', help='output JSON only')
    commands = p.add_subparsers(dest='action', required=True)
    put = commands.add_parser('put', help='create or revise a note', allow_abbrev=False)
    put.add_argument('target', metavar='KIND|ID@REV', help=', '.join(KINDS))
    put.add_argument('text', nargs='?')
    for name in (*RELATIONS, 'file', 'git'):
        put.add_argument('--' + name.replace('_', '-'), action='append', default=[],
                         metavar={'file': 'PATH', 'git': 'COMMIT:PATH'}.get(name, 'ID[@REV]'))
    put.add_argument('--clear', choices=['about', 'based-on', 'from', 'files'], action='append', default=[])
    status = put.add_mutually_exclusive_group()
    status.add_argument('--withdraw', metavar='REASON')
    status.add_argument('--restore', action='store_true')
    show = commands.add_parser('show', help='inspect a note, its evidence, and incoming references', allow_abbrev=False)
    show.add_argument('target', metavar='ID[@REV]')
    find = commands.add_parser('find', help='search current notes or configured Git sources', allow_abbrev=False)
    find.add_argument('keyword', nargs='?', default='')
    find.add_argument('--kind', choices=KINDS)
    find.add_argument('--by')
    find.add_argument('--from', '--source', dest='source', help='match a source ID[@REV] or part of an attachment path')
    find.add_argument('--files', action='store_true', help='search only the Git sources listed in sources.toml')
    return p


def run(args, home):
    if args.action == 'find' and args.files:
        if args.kind or args.by or args.source:
            raise ValueError('--files cannot be combined with note filters')
        return Sources(home).search(args.keyword)

    from .store import transaction

    writing = args.action == 'put'
    if writing:
        actor = os.getenv('MREA_ACTOR', '').strip()
        if not actor:
            raise ValueError('Set MREA_ACTOR to a nonempty name before writing')
        if args.target not in KINDS and '@' not in args.target:
            raise ValueError('Use ' + '/'.join(KINDS) + ' to create a note or ID@REV to revise one')
        if args.text is not None and not args.text.strip():
            raise ValueError('Note text cannot be blank')
        links = [(rel, target) for rel in RELATIONS for target in getattr(args, rel)]
        change = args.withdraw is not None or args.restore
        if change and (args.text is not None or links or args.clear or args.file or args.git):
            raise ValueError('Withdraw or restore a note separately from content changes')
        if not change and not (args.text or links or args.clear or args.file or args.git):
            raise ValueError('Provide note text or a revision to apply')
        attachments = [files.local(name) for name in args.file]
        if args.git:
            sources = Sources(home)
            attachments.extend(sources.snapshot(spec) for spec in args.git)

    with transaction(home, writing) as (graph, created):
        if writing:
            result = graph.put(args, actor, links, attachments)
            result['created_store'] = created
        elif args.action == 'show':
            result = graph.show(args.target)
        else:
            result = graph.find(args)
    if args.action == 'show':
        result['files'] = [files.load(home / 'store' / 'objects', ref) for ref in result['files']]
    return result


def main():
    args = parser().parse_args()
    raw = os.getenv('MREA_HOME', '')
    try:
        if not Path(raw).is_absolute() or not Path(raw).is_dir():
            raise ValueError('MREA_HOME must be the absolute path of an existing directory')
        home = Path(raw).resolve(strict=True)
        result = dict(run(args, home), home=str(home))
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        error = {'home': raw, 'error': str(exc)}
        if args.action == 'put':
            error['hint'] = 'Save a Markdown draft. Check mrea find or mrea show to see whether the write succeeded before retrying.'
        print(json.dumps(error, ensure_ascii=False) if args.json else '\n'.join(error.values()), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        from .display import render
        render(result)
    return 0
