"""Build a single wheel and distribute it with three local skill packages."""

import argparse
import json
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKET = 'mrea-local'
RECOMMENDED = ('research-plan', 'research-launch', 'research-launch-herdr', 'research-closeout')
INSTRUCTIONS = {
    'pi': '''pi install "$PWD"
# New session: /skill:mrea
# Update: replace the package contents in place, then run /reload in Pi.
# Uninstall: pi remove "$PWD"''',
    'codex': '''codex plugin marketplace add "$PWD"
codex plugin add mrea@mrea-local
# New session: $mrea:mrea
# Update: replace the package in place, remove and add the plugin, then start a new session.
# Uninstall: codex plugin remove mrea@mrea-local''',
    'claude': '''claude plugin marketplace add "$PWD"
claude plugin install mrea@mrea-local
# New session: /mrea:mrea
# Update: replace the package in place, then run claude plugin update mrea@mrea-local
# Uninstall: claude plugin uninstall mrea@mrea-local''',
}


def manifest(path, **fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fields, indent=2, ensure_ascii=False) + '\n')


def build(*, recommended=False):
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']
    meta = {'name': 'mrea', 'version': project['version'], 'description': project['description']}
    dist = ROOT / 'dist'
    skills = ['mrea']
    guidance = 'Build with --recommended from source for optional planning, launch and closeout skills.'
    if recommended:
        dist /= 'recommended'
        skills.extend(RECOMMENDED)
        guidance = ('Use research-launch with a user-selected multi-agent tool or research-launch-herdr '
                    'inside Herdr. Collaboration tools are not bundled.')
    dist.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dist) as tmp:
        stage = Path(tmp)
        subprocess.run(['uv', 'build', '--wheel', '--out-dir', stage], cwd=ROOT, check=True)
        wheel, = stage.glob('*.whl')
        constraints = stage / 'constraints.txt'
        subprocess.run(['uv', 'export', '--locked', '--no-dev', '--no-emit-project', '--no-hashes',
                        '--no-header', '-o', constraints], cwd=ROOT, check=True)
        for host, instructions in INSTRUCTIONS.items():
            package = stage / host
            plugin = package if host == 'pi' else package / 'plugins/mrea'
            for name in skills:
                directory = plugin / 'skills' / name
                directory.mkdir(parents=True)
                shutil.copyfile(ROOT / 'skills' / name / 'SKILL.md', directory / 'SKILL.md')
                references = ROOT / 'skills' / name / 'references'
                if references.is_dir():
                    shutil.copytree(references, directory / 'references')
            shutil.copy(wheel, package)
            shutil.copy(constraints, package)
            if host == 'pi':
                manifest(package / 'package.json', **meta, keywords=['pi-package'], pi={'skills': ['./skills']})
            elif host == 'codex':
                schema = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
                manifest(plugin / 'plugin.json', **meta, **{'$schema': schema})
                manifest(plugin / '.codex-plugin/plugin.json', **meta, skills='./skills/')
                manifest(package / '.agents/plugins/marketplace.json', name=MARKET, plugins=[{
                    'name': 'mrea', 'source': {'source': 'local', 'path': './plugins/mrea'},
                    'policy': {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'},
                    'category': 'Productivity',
                }])
            else:
                manifest(plugin / '.claude-plugin/plugin.json', **meta)
                manifest(package / '.claude-plugin/marketplace.json', name=MARKET, owner={'name': 'MREA'},
                         plugins=[dict(meta, source='./plugins/mrea')])
            (package / 'README.md').write_text(f'''# mrea {project['version']} · {host}

Copy this entire directory, including hidden files, to a permanent location and open a terminal there.
Use Linux, uv, Git, and Python 3.13. Installation downloads runtime dependencies by default.
Install the CLI once per version across all hosts. Add `--force` to `uv tool install` when updating.

```bash
uv tool install --python 3.13 -c constraints.txt ./{wheel.name}
export PATH="$(uv tool dir --bin):$PATH"
mrea --help
{instructions}
```

For offline installation, preinstall Python and supply wheels for the target platform matching
`constraints.txt`. Append `--offline --no-index --find-links /absolute/path/to/wheels` to the install command.
Start the host with the PATH shown above. Document the absolute path of the existing shared directory
(`MREA_HOME`) and each participant's `MREA_ACTOR` in the research project's standing instructions.

Included skills: {', '.join(skills)}. Only `mrea` is needed for shared records.
{guidance}

The core skill follows your language in conversation and writes research documents and agent handoffs in
English by default. You can request another language. Original evidence stays in its source language.

Removing the plugin leaves the records and shared CLI intact. Only run `uv tool uninstall {project['name']}`
when no host needs the CLI.
''')
        for host in INSTRUCTIONS:
            destination = dist / host
            if destination.exists():
                shutil.rmtree(destination)
            (stage / host).rename(destination)
            print(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recommended', action='store_true',
                        help='Build core plus optional research skills under dist/recommended/')
    build(recommended=parser.parse_args().recommended)
