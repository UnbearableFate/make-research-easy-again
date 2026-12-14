"""Read explicitly selected Git blobs without checking out or refreshing an index."""

import os
import subprocess
import tomllib
from functools import cache
from pathlib import Path

from .files import LIMIT


class Sources:
    def __init__(self, home: Path):
        config = home / 'sources.toml'
        self.config = tomllib.loads(config.read_text()) if config.exists() else {}
        repo = self.config.get('repo', os.getcwd())
        if not isinstance(repo, str) or not Path(repo).is_absolute():
            raise ValueError('sources.toml: repo must be an absolute path')
        self.repo = Path(repo)
        self.resolve = cache(self.resolve)

    def git(self, *args, cwd=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        p = subprocess.run(
            ['git', '--no-optional-locks', '--literal-pathspecs', '-C', cwd or self.repo, *args],
            env=dict(env, GIT_NO_LAZY_FETCH='1', GIT_NO_REPLACE_OBJECTS='1', GIT_TERMINAL_PROMPT='0'),
            capture_output=True, timeout=20, check=False,
        )
        if p.returncode or (args[0] == 'rev-parse' and p.stderr):
            raise ValueError(p.stderr.decode(errors='replace').strip() or f'git {args[0]}: differences found or verification failed')
        return p.stdout

    def resolve(self, ref):
        try:
            return self.git('rev-parse', '--verify', '--end-of-options', f'{ref}^{{commit}}').decode().strip(), None
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            return None, str(exc)

    def scope(self, spec, info):
        if not isinstance(spec, str) or not spec.strip():
            raise ValueError('Git source must be a nonempty string')
        ref, sep, path = spec.partition(':')
        if not sep or not ref or not path or path.startswith('/') or '..' in path.split('/'):
            raise ValueError(f'Expected REF:REPO_RELATIVE_PATH, got {spec}')
        commit, error = self.resolve(ref)
        info.update(ref=ref, commit=commit, path=path)
        if error:
            raise ValueError(f'{ref}: {error}')
        return commit, path

    def entries(self, commit, path):
        directory = path.endswith('/')
        rows = self.git('ls-tree', '--full-tree', '-r', '-l', '-z', commit, '--', path)
        if not rows:
            raise ValueError(f'Path not found: {commit}:{path}')
        for row in rows.rstrip(b'\0').split(b'\0'):
            header, name = row.split(b'\t', 1)
            name = name.decode()
            if directory and not name.lower().endswith('.md'):
                continue
            if not directory and name != path:
                raise ValueError('Directory paths must end with /')
            yield name, header.split()

    def blob(self, entry):
        mode, kind, oid, size = entry
        if kind != b'blob' or not mode.startswith(b'100'):
            raise ValueError('Not a regular file')
        if int(size) > LIMIT:
            raise ValueError('File exceeds 4 MiB; use a small manifest instead')
        return self.git('cat-file', 'blob', oid)

    def snapshot(self, spec, info=None):
        commit, path = self.scope(spec, info if info is not None else {})
        if path.endswith('/'):
            raise ValueError('Specify a single file')
        _, entry = next(self.entries(commit, path))
        return f'{commit}:{path}', self.blob(entry)

    def check_worktree(self, ref, commit, path, data):
        branch = ref if ref.startswith('refs/heads/') else 'refs/heads/' + ref
        trees = self.git('worktree', 'list', '--porcelain', '-z').split(b'\0\0')
        matches = []
        for tree in trees:
            fields = dict(item.split(b' ', 1) for item in tree.split(b'\0') if b' ' in item)
            if fields.get(b'branch') == os.fsencode(branch):
                matches.append(fields)
        if len(matches) != 1 or matches[0].get(b'HEAD') != commit.encode():
            raise ValueError('Branch is not checked out in exactly one worktree or its commit has changed')
        cwd = Path(os.fsdecode(matches[0][b'worktree']))
        self.git('diff-index', '--cached', '--quiet', commit, '--', path, cwd=cwd)
        self.git('diff-files', '--quiet', '--', path, cwd=cwd)
        file = cwd / path
        if file.is_symlink() or not file.is_file() or file.stat().st_size != len(data) or file.read_bytes() != data:
            raise ValueError('The worktree register differs from the committed file')

    def authority(self, spec):
        result = {
            'spec': spec, 'status': 'Current authorization unverified',
            'notice': 'The committed register does not grant new authorization. The latest user instructions take precedence.',
        }
        try:
            _, data = self.snapshot(spec, result)
            result['content'] = data.decode()
            self.check_worktree(result['ref'], result['commit'], result['path'], data)
            result['status'] = 'Register matches the commit'
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            result['error'] = str(exc)
        return result

    def search(self, keyword):
        scopes, hits = [], []
        read = self.config.get('read', {})
        if not isinstance(read, dict) or any(not name.strip() for name in read):
            raise ValueError('Expected a [read] table keyed by research area')
        for actor, specs in read.items():
            if not isinstance(specs, list) or not all(isinstance(s, str) for s in specs):
                raise ValueError(f'[read] {actor} must be an array of paths')
            for spec in specs:
                scope = {'by': actor, 'spec': spec, 'checked': [], 'errors': []}
                scopes.append(scope)
                try:
                    commit, path = self.scope(spec, scope)
                    for name, entry in self.entries(commit, path):
                        try:
                            text = self.blob(entry).decode()
                            if '\0' in text:
                                raise ValueError('Not a text file')
                        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                            scope['errors'].append(f'{name}: {exc}')
                            continue
                        scope['checked'].append(name)
                        heading = ''
                        for i, line in enumerate(text.splitlines(), 1):
                            if line.startswith('#'):
                                heading = line
                            if keyword in line:
                                hits.append({
                                    'by': actor, 'source': f'{commit}:{name}',
                                    'line': i, 'heading': heading, 'text': line,
                                })
                except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                    scope['errors'].append(str(exc))
        result = {'scopes': scopes, 'matches': hits}
        if not hits:
            result['notice'] = 'No matches in the searched files' if scopes else 'No [read] scopes configured'
        if 'authority' in self.config:
            result['authority'] = self.authority(self.config['authority'])
        return result
