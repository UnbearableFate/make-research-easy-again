# Make Research Easy Again

Pi、Codex CLI、Claude Code 和普通终端共用一张研究图。`mrea put` 保存计划、问题、观察与判断；`show` 核对原件并反查引用；`find` 找现有记录或指定分支上的材料。它不安排实验、不推断许可，也不需要后台进程。

## 从源码开始

从仓库根目录执行。需要 Linux、uv、Git（实测 2.43）以及能获取 Python 3.13 和依赖的环境。在 Miyabi 上请用计算节点。

```bash
uv sync --locked --python 3.13
uv run mrea --help

demo=$(mktemp -d)
export MREA_HOME="$demo/records" MREA_ACTOR=B
mkdir "$MREA_HOME"
printf '事前判据：误差比不高于 0.80。\n' > "$demo/plan.md"
note() { uv run mrea --json put "$@" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])'; }
p=$(note plan '检验低秩候选' --file "$demo/plan.md")
o=$(note observation '六格均未达标' --about "$p@1")
uv run mrea put question '单步与多步为何相反？' --from "$o@1"
uv run mrea put judgment '停止该候选' --based-on "$o@1"
uv run mrea show "$o"
uv run mrea find 低秩
```

真实项目在所有工作树之外预建**持久、绝对路径**的共享目录。把路径和各方署名写入研究仓库的 `AGENTS.md` 等长期说明，每次调用都传入。`put` 必须有非空 `MREA_ACTOR`，查询无需署名。第一次写入只接受空目录或仅有 `sources.toml` 的目录；初始化在同一文件系统的可写父目录暂存，成功后原子发布。读取不会建库。

## 版本与原文

- `put plan|question|observation|judgment '正文'`。`--about` 讨论对象，`--from` 来源或启发，`--based-on` 判断依据；均可重复。裸 ID 在写入时固定到具体版本。建议用 `mrea --json put …` 核对 `home`、`created_store`、`by`、`id`、`rev`、`links` 和 `changes`。
- `show ID` 查最新版和各版入边；`show ID@1` 只查该版原文及直接关联。两种查询都列版本史。旧版或已撤回的请求不是现行承诺。判断保留当时观察与原有来源，另按 ID 汇总一跳来源，区分后补和已移除的关系。共同来源不等于独立复现，不能按种子号自动合并。
- `find [子串] [--kind observation] [--by E] [--from ID@1]` 查现版；`--source` 与 `--from` 同义，也可传附件出处子串。撤回不删除记录，复核提示随当前状态计算。
- `put ID@1 '修订正文'` 追加版本，不迁移入边。默认继承并追加去重；例如 `put ID@2 --clear based-on --based-on OTHER@1`，可清空 `about`、`from`、`based-on`、`files`。并发冲突先核对差异。`put ID@3 --withdraw '输入错位'` 撤回整个 ID，普通修订不恢复；误撤用 `put ID@4 --restore`。
- `--file 路径` 相对调用目录，`--git 提交:路径` 相对 Git 根目录。每份最多 4 MiB；`show` 校验 BLAKE2b 并显示 UTF-8 原文，二进制给出副本路径。大数据只附小清单，列实际代码、配置、输出位置与校验值、用量、失败、重试和偏离。缺失材料明确注明。

## 两个终端，共用一份记录

两个工作树分别执行下面的公共设置，替换成同一组绝对路径。安装了独立 CLI 时可直接用 `mrea` 代替 `research`。

```bash
plugin=/绝对路径/make-research-easy-again
records=/共享路径/项目/records
research() { MREA_HOME="$records" MREA_ACTOR="$actor" uv run --project "$plugin" mrea "$@"; }
```

1. E 终端：`actor=E; research --json put observation 'seed 0 第 1280 步快照'`。记下返回的 ID。
2. F 终端：`actor=F; research find 快照`，再用实际 ID 执行 `research put plan 'F → E：请保留至 F 明确释放，尚未确认' --about ID@1`。
3. **无宿主恢复**：关掉两端，重开终端并重新做公共设置。`actor=E; research find 快照`，`research show ID` 看跨版申请、登记和各方释放，再 `research show ID@1` 对原文。清理前核对最新清单、作业和用户指令；F 用完不解除 E-LM 的依赖。
4. **可选通知**：先保存，再向已确认空闲的 E 会话发送「F 申请保留 1280 快照，待你确认；见 REQUEST_ID@1」。失败就提供这句可复制的引用，不自动重发。作业提议与实际结果分开记，复用判断直接引用对方结果。详见[共用技能](skills/mrea/SKILL.md)。

## 跨分支查证（可选）

先用 `git grep -n 峰值 main research/e research/f -- docs/` 和 `git show main:docs/a.md` 核对。把常查范围写入 `$MREA_HOME/sources.toml`：

```toml
repo = "/项目/main"
authority = "main:docs/resources.tsv"
[read]
A = ["main:docs/a.md"]
E = ["research/e:docs/e.md"]
F = ["research/f:docs/"]
```

`research find --files 峰值` 只查声明的已提交文本，目录以 `/` 结尾且只递归查 Markdown。检查范围、缺失项、标题与行号，零命中不是全项目不存在。用 `research put observation '第 41–64 步，第 5 层' --git 提交号:docs/a.md` 固定原文。未指定 `repo` 时用调用者所在仓库。登记文件单列，不受关键词过滤；查询不切分支、不刷新索引。未检出、不可读或有未提交变更时当前授权未核实；即使登记与提交一致也不是新授权。

## 一次构建，按端安装

```bash
uv run --locked python scripts/build_plugins.py
# 把所选 dist/<宿主> 整个目录（包括隐藏文件）复制到稳定位置。以 Pi 包为例：
cd dist/pi
uv tool install --python 3.13 -c constraints.txt ./*.whl
export PATH="$(uv tool dir --bin):$PATH"
mrea --help
```

每个包都含相同 wheel、运行时约束、技能和本端 `README.md`。同版本 CLI 装一次即可，更新加 `--force`。从设置好 PATH 的终端启动宿主；分别在对应包目录执行：

| 宿主（实测版本） | 启用 | 新会话调用 | 卸载 |
| --- | --- | --- | --- |
| Pi 1.10.0 | `pi install "$PWD"` | `/skill:mrea` | `pi remove "$PWD"` |
| Codex CLI 0.177.4 | `codex plugin marketplace add "$PWD"`，`codex plugin add mrea@mrea-local` | `$mrea:mrea` | `codex plugin remove mrea@mrea-local` |
| Claude Code 2.1.346 | `claude plugin marketplace add "$PWD"`，`claude plugin install mrea@mrea-local` | `/mrea:mrea` | `claude plugin uninstall mrea@mrea-local` |

更新时替换稳定目录：Pi `/reload`；Codex 移除并重新添加插件；Claude `claude plugin update mrea@mrea-local`，重开会话。卸载单端不移除共享 CLI 或研究库。全部停用后才考虑 `uv tool uninstall make-research-easy-again`。

离线安装 CLI 需预装 Python 3.13，另备与系统、架构匹配的依赖 wheel。例如在匹配的联网机器运行 `uvx --python 3.13 pip download --only-binary=:all: --no-deps -r constraints.txt -d wheels`，复制后给安装命令追加 `--offline --no-index --find-links /绝对路径/wheels`。不包含宿主或云模型离线能力。

## 验证与边界

- 在仓库根目录运行 `uv run pytest -q`（含三套独立工具目录及空缓存安装，默认联网）；设置 `MREA_WHEELHOUSE=/绝对路径/wheels` 可离线验证安装。实测 Miyabi `mg0048`，Linux aarch64、uv 0.11.26、Python 3.13.13、LatticeDB 0.19.0、NumPy 2.5.5。
- 构建后，在三宿主均已安装且允许回环网络和工具执行的计算环境运行 `uv run --locked python tests/hosts.py`。使用临时 HOME、真实宿主、本地市场、独立 CLI 和临时共享库；由本地固定响应代替云端模型，只有请求出现技能正文才返回工具调用。验证写入、反查和卸载 Pi 后的接续，不验证云端登录、模型判断或自动选技能。见[验收记录](plan/04-plugins.md)。
- 同节点 `/tmp` 与 `/work`（Lustre）验证了读写、进程并发、事务回滚和强杀未提交进程后的重开。库目录锁最多等 10 秒。**未验证双节点并发，写入请集中在同一已验证节点**；不要用单节点结果推断跨节点锁语义。
- 格式版本 1。备份时停止写入，复制整个 `MREA_HOME`（含 `store/`、附件与配置），不要只拷贝图文件。未知版本拒绝打开，不自动迁移。失败、离线或提交结果不明时先保存 Markdown，恢复后用 `find`、`show` 确认再补记；勿自行清空损坏的目录。首次建库被强杀可能在父目录留下 `.mrea-init-*`，它不是已发布库。
