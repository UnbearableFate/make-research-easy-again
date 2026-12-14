import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

CLI = Path(sys.executable).with_name('mrea')


class Project:
    def __init__(self, root):
        self.root = root
        self.home = root / 'records'
        self.home.mkdir()

    def start(self, *args, by='B', cwd=None, home=None):
        return subprocess.Popen([CLI, '--json', *args], cwd=cwd or self.root, text=True,
                                env=dict(os.environ, MREA_ACTOR=by, MREA_HOME=str(home or self.home)),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    @staticmethod
    def finish(proc, fail=False):
        out, err = proc.communicate(timeout=30)
        assert proc.returncode == int(fail), (proc.args, out, err)
        if fail:
            assert not out
            return json.loads(err)['error']
        assert not err
        return json.loads(out)

    def __call__(self, *args, fail=False, **kw):
        return self.finish(self.start(*args, **kw), fail)

    def put(self, *args, **kw):
        note = self('put', *args, **kw)
        assert note['home'] == str(self.home) and note['by'] == kw.get('by', 'B')
        return f"{note['id']}@{note['rev']}"

    def race(self, dirs):
        jobs = [self.start('put', 'plan', actor, by=actor, cwd=path) for actor, path in dirs.items()]
        notes = [self.finish(job) for job in jobs]
        assert sum(n['created_store'] for n in notes) == 1
        assert {n['by'] for n in self('find')['notes']} == set(dirs)
        uid = notes[0]['id']
        jobs = [self.start('put', uid + '@1', actor + '修改', by=actor, cwd=path) for actor, path in dirs.items()]
        assert sorted(p.wait(timeout=30) for p in jobs) == [0, 1]
        for job in jobs:
            if job.returncode:
                error = self.finish(job, True)
                assert 'Revision conflict' in error and uid + '@2' in error and '修改' in error
            else:
                assert self.finish(job)['rev'] == 2
        assert len(self('show', uid)['history']) == 2


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path)
