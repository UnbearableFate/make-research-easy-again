"""Build a single wheel and distribute it with three local skill packages."""

import json
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKET = 'mrea-local'
INSTRUCTIONS = {
    'pi': '''pi install "$PWD"
# 新会话 /skill:mrea；更新时替换原目录内容后 /reload
# 卸载：pi remove "$PWD"''',
    'codex': '''codex plugin marketplace add "$PWD"
codex plugin add mrea@mrea-local
# 新会话选择 $mrea:mrea；卸载：codex plugin remove mrea@mrea-local
# 更新时替换原目录，移除并重新添加插件，再启动新会话。''',
    'claude': '''claude plugin marketplace add "$PWD"
claude plugin install mrea@mrea-local
# 新会话调用 /mrea:mrea；升级：替换原目录后 claude plugin update mrea@mrea-local
# 卸载：claude plugin uninstall mrea@mrea-local''',
}


def manifest(path, **fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fields, indent=2, ensure_ascii=False) + '\n')


def build():
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']
    meta = {'name': 'mrea', 'version': project['version'], 'description': project['description']}
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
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
            skill = plugin / 'skills/mrea/SKILL.md'
            skill.parent.mkdir(parents=True)
            shutil.copyfile(ROOT / 'skills/mrea/SKILL.md', skill)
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

复制整个目录（含隐藏文件）到稳定位置，进入该目录。使用 Linux、uv、Git 和 Python 3.13。
默认需联网获取运行时依赖；同版本 CLI 只安装一次，更新时加 `--force`。

```bash
uv tool install --python 3.13 -c constraints.txt ./{wheel.name}
export PATH="$(uv tool dir --bin):$PATH"
mrea --help
{instructions}
```

离线需预装解释器，另备与目标匹配、版本见 constraints.txt 的依赖 wheel，给安装命令追加
`--offline --no-index --find-links /依赖目录`。从上述 PATH 启动宿主。
把预建共享库绝对路径 MREA_HOME 和方向署名 MREA_ACTOR 的约定写入研究项目说明。
卸载插件不删除研究记录或共享 CLI。全部停用后才考虑 `uv tool uninstall {project['name']}`。
''')
        for host in INSTRUCTIONS:
            destination = dist / host
            if destination.exists():
                shutil.rmtree(destination)
            (stage / host).rename(destination)
            print(destination)


if __name__ == '__main__':
    build()
