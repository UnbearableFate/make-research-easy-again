import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_build_and_install(tmp_path):
    # Build from the minimal inputs, not an existing dist/ or editable install.
    source = tmp_path / 'source'
    source.mkdir()
    for name in ['pyproject.toml', 'uv.lock', 'README.md']:
        shutil.copy(ROOT / name, source)
    for name in ['src', 'skills', 'scripts']:
        shutil.copytree(ROOT / name, source / name, ignore=shutil.ignore_patterns('__pycache__'))
    subprocess.run([sys.executable, 'scripts/build_plugins.py'], cwd=source, check=True)
    subprocess.run([sys.executable, 'scripts/build_plugins.py', '--recommended'], cwd=source, check=True)
    meta = tomllib.loads((source / 'pyproject.toml').read_text())['project']
    engine, = [x for x in tomllib.loads((source / 'uv.lock').read_text())['package'] if x['name'] == 'latticedb']
    wheel_data = set()
    for host in ('pi', 'codex', 'claude'):
        base = tmp_path / host
        package = shutil.copytree(source / 'dist' / host, base / 'package')
        assert not any(p.is_symlink() for p in package.rglob('*'))
        if host == 'pi':
            plugin = package
            manifest = json.loads((plugin / 'package.json').read_text())
            assert manifest['pi']['skills'] == ['./skills']
        else:
            market = '.agents/plugins' if host == 'codex' else '.claude-plugin'
            catalog = json.loads((package / market / 'marketplace.json').read_text())
            assert catalog['name'] == 'mrea-local'
            entry, = catalog['plugins']
            location = entry['source']
            assert (location['path'] if host == 'codex' else location) == './plugins/mrea'
            plugin = package / 'plugins/mrea'
            manifest = json.loads((plugin / f'.{host}-plugin/plugin.json').read_text())
            if host == 'codex':
                portable = json.loads((plugin / 'plugin.json').read_text())
                assert portable['version'] == manifest['version'] and portable['name'] == 'mrea'
        assert manifest['name'] == 'mrea' and manifest['version'] == meta['version']
        assert {p.name for p in (plugin / 'skills').iterdir()} == {'mrea'}
        expanded = source / 'dist/recommended' / host / plugin.relative_to(package) / 'skills'
        names = {'mrea', 'research-plan', 'research-launch', 'research-launch-herdr', 'research-closeout'}
        assert {p.name for p in expanded.iterdir()} == names
        for name in names:
            body = (expanded / name / 'SKILL.md').read_text()
            assert body == (source / 'skills' / name / 'SKILL.md').read_text()
            assert body.startswith(f'---\nname: {name}\ndescription: ')
        template = 'research-plan/references/execution.md'
        assert (expanded / template).read_bytes() == (source / 'skills' / template).read_bytes()
        skill = 'skills/mrea/SKILL.md'
        assert (plugin / skill).read_bytes() == (source / skill).read_bytes()
        prompt = (plugin / skill).read_text()
        assert "Reply in the user's preferred language" in prompt
        assert 'in English by default' in prompt and 'Preserve original evidence' in prompt
        assert 'explicit user requests and project language conventions' in prompt
        assert 'in English by default' in (package / 'README.md').read_text().replace('\n', ' ')
        wheel, = package.glob('*.whl')
        constraints = package / 'constraints.txt'
        wheel_data.add((wheel.read_bytes(), constraints.read_bytes()))
        assert 'pytest' not in constraints.read_text()
        bin_dir = base / 'bin'
        env = dict(os.environ, UV_TOOL_DIR=str(base / 'tools'), UV_TOOL_BIN_DIR=str(bin_dir),
                   UV_CACHE_DIR=str(base / 'cache'), PATH=f"{bin_dir}:{os.environ['PATH']}")
        cmd = ['uv', 'tool', 'install', '--python', '3.13', '-c', constraints, wheel]
        if wheelhouse := os.getenv('MREA_WHEELHOUSE'):
            cmd.extend(['--offline', '--no-index', '--find-links', wheelhouse])
        subprocess.run(cmd, cwd=base, env=env, check=True)
        assert shutil.which('mrea', path=env['PATH']) == str(bin_dir / 'mrea')
        python = base / 'tools' / meta['name'] / 'bin/python'
        version = subprocess.check_output([python, '-c', 'import importlib.metadata as m; print(m.version("latticedb"))'],
                                          cwd=base, env=env, text=True)
        assert version.strip() == engine['version']
        records = base / 'records'
        records.mkdir()
        env.update(MREA_HOME=str(records), MREA_ACTOR=host)
        help_text = subprocess.check_output(['mrea', '--help'], env=env, cwd=base, text=True)
        assert 'Shared research notes' in help_text and 'create or revise a note' in help_text
        out = subprocess.check_output(['mrea', '--json', 'put', 'plan', 'test'], env=env, cwd=base)
        assert json.loads(out)['by'] == host
    assert len(wheel_data) == 1
