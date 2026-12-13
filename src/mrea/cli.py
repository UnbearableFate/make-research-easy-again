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
    p = argparse.ArgumentParser(prog='mrea', description='共享研究记录 · MREA_HOME 为预建绝对目录，写入需 MREA_ACTOR', allow_abbrev=False)
    p.add_argument('--json', action='store_true', help='仅输出 JSON')
    commands = p.add_subparsers(dest='action', required=True)
    put = commands.add_parser('put', help='新增或修订', allow_abbrev=False)
    put.add_argument('target', metavar='KIND|ID@REV', help=', '.join(KINDS))
    put.add_argument('text', nargs='?')
    for name in (*RELATIONS, 'file', 'git'):
        put.add_argument('--' + name.replace('_', '-'), action='append', default=[],
                         metavar={'file': 'PATH', 'git': 'COMMIT:PATH'}.get(name, 'ID[@REV]'))
    put.add_argument('--clear', choices=['about', 'based-on', 'from', 'files'], action='append', default=[])
    status = put.add_mutually_exclusive_group()
    status.add_argument('--withdraw', metavar='原因')
    status.add_argument('--restore', action='store_true')
    show = commands.add_parser('show', help='查原文、依据和反向关联', allow_abbrev=False)
    show.add_argument('target', metavar='ID[@REV]')
    find = commands.add_parser('find', help='查当前记录或指定 Git 范围', allow_abbrev=False)
    find.add_argument('keyword', nargs='?', default='')
    find.add_argument('--kind', choices=KINDS)
    find.add_argument('--by')
    find.add_argument('--from', '--source', dest='source', help='来自 ID[@REV] 或附件出处子串')
    find.add_argument('--files', action='store_true', help='只查 sources.toml 声明的提交')
    return p


def run(args, home):
    if args.action == 'find' and args.files:
        if args.kind or args.by or args.source:
            raise ValueError('--files 不与记录过滤条件混用')
        return Sources(home).search(args.keyword)

    from .store import transaction

    writing = args.action == 'put'
    if writing:
        actor = os.getenv('MREA_ACTOR', '').strip()
        if not actor:
            raise ValueError('写入需要非空 MREA_ACTOR')
        if args.target not in KINDS and '@' not in args.target:
            raise ValueError('新建请用 ' + '/'.join(KINDS) + '；修订必须指定 ID@rev')
        if args.text is not None and not args.text.strip():
            raise ValueError('正文不能为空')
        links = [(rel, target) for rel in RELATIONS for target in getattr(args, rel)]
        change = args.withdraw is not None or args.restore
        if change and (args.text is not None or links or args.clear or args.file or args.git):
            raise ValueError('撤回或恢复须单独操作，不能同时改写内容')
        if not change and not (args.text or links or args.clear or args.file or args.git):
            raise ValueError('缺少正文或修订项')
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
            raise ValueError('MREA_HOME 必须指向预建目录的绝对路径')
        home = Path(raw).resolve(strict=True)
        result = dict(run(args, home), home=str(home))
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        error = {'home': raw, 'error': str(exc)}
        if args.action == 'put':
            error['hint'] = '先保存 Markdown；用 mrea find 或 mrea show 核实是否写入，再补记。'
        print(json.dumps(error, ensure_ascii=False) if args.json else '\n'.join(error.values()), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        from .display import render
        render(result)
    return 0
