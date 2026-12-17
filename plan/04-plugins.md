# 04 · 构建并验收 Pi、Codex、Claude Code 三端插件

**最终交付：三个可以分别安装的插件，共用一个 `mrea` 内核。** 只交付 CLI、裸 `SKILL.md` 或只在 Pi 上跑通，都不算完成。目标是本地安装和团队分发，不要求发布到公共市场。

## 一次构建，三个产物

1. 复用 01–02 的 Python 包和 03 的 `skills/mrea/SKILL.md`。版本取自 `pyproject.toml`。只为宿主写必要的清单、安装入口及少量使用说明，不复制业务代码，不增加数据库结构或研究命令。
2. 实现统一构建入口 `uv run --locked python scripts/build_plugins.py`。从干净检出构建一次 CLI wheel，用 `uv export --locked --no-dev --no-emit-project --no-hashes -o constraints.txt` 导出运行时约束。三个目录各含同一份 wheel、约束和本端安装说明，不引用开发机绝对路径、仓库外软链接、`.venv` 或真实研究数据。
3. CLI wheel 不包含依赖。说明如何用 `uv tool install --python 3.13 -c <约束文件> <wheel 路径>` 独立安装并让宿主找到 `mrea`。默认需能获取依赖；面向离线节点时另备匹配目标 Python、系统和架构的依赖 wheel，使用已有解释器及 `--offline --no-index --find-links <依赖目录>` 验证，未验证不声称离线可用。
4. 写明各端启用、更新和卸载方式。多端共存只需安装一次同版本 CLI；卸载一个插件不移除共享 CLI 或研究记录。

| 产物 | 宿主入口与验收方式 |
| --- | --- |
| `dist/pi/` | [Pi Package](https://github.com/earendil-works/pi/tree/main/packages/coding-agent/docs/packages.md)：根 `package.json` 通过 `pi.skills` 声明 `./skills`。从稳定的本地目录 `pi install <目录>`，新会话验证 `/skill:mrea`。 |
| `dist/codex/` | [Codex 插件](https://developers.openai.com/codex/plugins/build/)：`.agents/plugins/marketplace.json` 指向 `./plugins/mrea`。按官方便携格式使用根 `plugin.json` 和 `skills/`；`.codex-plugin/plugin.json` 是兼容入口，按目标 CLI 版本验证。用 `codex plugin marketplace add <目录>`、`codex plugin add mrea@<市场名>` 或该版本等价方式安装并实际调用，不能只检查市场可见。 |
| `dist/claude/` | [Claude Code 插件](https://code.claude.com/docs/en/plugins/create)：`.claude-plugin/marketplace.json` 指向 `./plugins/mrea`，插件内含 `.claude-plugin/plugin.json` 和 `skills/`。通过本地市场安装并调用；`--plugin-dir` 仅作开发检查。 |

三端默认只包含 `mrea/SKILL.md`。`uv run --locked python scripts/build_plugins.py --recommended` 另在 `dist/recommended/<host>` 构建同名可选版本，附带 `research-plan` 和示例、`research-launch`（用户指定多 Agent 工具）、`research-launch-herdr`（默认 Herdr）、`research-closeout`。两种版本择一安装，不改变内核或研究记录。下方宿主验收仅指核心技能，不代表已验证真实团队调度。构建前核对目标宿主版本的文档和帮助；若格式有变化，改对应的打包方式，不改研究数据模型。

## 验收

自动测试：在允许运行项目的节点执行 `uv run pytest -q`，覆盖构建、清单、市场路径、技能和版本。把产物复制到源码树外，逐包使用独立临时 `UV_TOOL_DIR`、`UV_TOOL_BIN_DIR` 和缓存，确认命中的 `mrea` 来自该临时目录，实际安装的图引擎版本与锁定版一致。离线测试从空缓存开始。

逐端实测：使用获许可、具备宿主所需网络和凭据的隔离环境，不在 Miyabi 登录节点跑项目或测试。隔离宿主配置与插件缓存，避免改动真实用户配置。每端从交付目录安装，新会话通过已加载的技能调用 `put`、`show`、`find`，不可误用源码树中的技能或 CLI。在根 README 写明安装步骤和实测版本，在下表记录结果及依据。

| 宿主 | 版本 | 构建 | 安装并加载 | 读写查询 | 验证依据 |
| --- | --- | --- | --- | --- | --- |
| Pi | 1.10.0 | 通过 | 本地包加载通过 | 通过 | `/skill:mrea` 写观察，重开反查 |
| Codex CLI | 0.177.4 | 通过 | 本地市场安装加载通过 | 通过 | `$mrea:mrea` 派生问题，卸载 Pi 后再查 |
| Claude Code | 2.1.346 | 通过 | 本地市场安装加载通过 | 通过 | `/mrea:mrea` 写判断，卸载 Pi 后再查 |

**实测范围和复现：** Miyabi `mg0048` 上 `uv run --locked python scripts/build_plugins.py`，再 `uv run --locked python tests/hosts.py`。三端为真实 CLI、新进程、隔离配置和包缓存，不使用开发树的技能或 CLI。仅模型端使用回环 HTTP 固定响应，不访问真实账号；先检查宿主请求包含技能正文，再发送工具调用，核对返回内容、临时库和版本。Codex 只写 `$mrea` 时未展开正文，改用带命名空间的 `$mrea:mrea` 后通过。不据此声称云端登录、模型自行选择技能或科学判断已验证。

`tests/test_packages.py` 分别从三个分发目录以独立缓存安装，校验命令路径、锁定版本和真实写入。另用 `MREA_WHEELHOUSE` 从空缓存离线安装通过，范围仅为已有 Python 3.13 的 Linux aarch64，依赖包须另备，见[安装说明](../README.md#build-and-install-plugins)。

**一次干净源码快照的实测摘要**（测试库已销毁，以下是返回的 ID 前缀，非固定样例）：`20 passed`，另以离线依赖复跑三包安装 `1 passed`。`pi:168a1945@1` 保存 `window 41-56`，`codex:29cfa776@1` 用 `from` 引用该观察，`claude:3d27fa34@1` 用 `about` 指向问题、`based_on` 指向观察。三次 `home` 相同，`created_store` 依次为 `true/false/false`。新 Pi 会话与卸载后的另两端均查到原文和这两条入边，独立 CLI 也能查到；脚本输出 `Host handoff passed`。

**跨端接续测试：** 同一系统账号、三个新会话。每次工具调用都带上同一预建临时目录的绝对路径 `MREA_HOME` 和各自的 `MREA_ACTOR`。Pi 保存观察，Codex 用 `--from` 派生问题，Claude Code 用 `--about`、`--based-on` 写判断。核对三次写入的 `home` 一致、仅首次建库、`by` 各异。重开 Pi 从原观察反查问题和判断，核对版本与原文。卸载任一端后，另两端与独立 CLI 仍能查询同一记录。

**语言验收：** 三端发同一份英文技能，研究记录、报告和 Agent 间交接默认用英文；用户对话跟随其语言，明确指定和项目约定可覆盖默认值。真实模型会话验收时，用中文询问并要求生成报告，核对中文答复、英文报告和未翻译的引文；再显式要求中文报告，核对覆盖生效。`tests/hosts.py` 只检查宿主传入相关指令，固定响应不能验证模型遵循情况。

**英文版回归（Linux x86_64）：** `uv run --locked pytest -q` 通过 21 项，三包构建和独立安装通过。用修改前的 CLI 建库后，新版可读中文记录和中日混合附件、追加英文问题并反查。`tests/hosts.py` 中 Pi 1.10.0 和 Codex CLI 0.177.4 均展开英文技能，但本机 Codex 沙箱启动工具时报告 `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted`，未完成三端接续。另用同一固定响应服务验证 Pi → Claude Code 2.1.345 → 独立 CLI 的双语记录交接通过。需在支持该沙箱的环境重跑三端测试；以上均非真实模型语言验收。

**完成条件：** 三端逐端实测和跨端接续都通过，才勾选总计划的 04。缺少宿主、凭据或测试许可时，列明未测项和复现步骤，继续交付已验证的部分；不把静态检查当作安装成功。
