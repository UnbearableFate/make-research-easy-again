# Make Research Easy Again

**If every chat session ended today, could a new team pick up the research tomorrow?** Make Research Easy Again (MREA) gives researchers and AI agents a shared, versioned research graph without prescribing how they work. It connects judgments to the evidence behind them, new questions to the findings and counterexamples that inspired them, and commitments to the work they affect. A new team can trace the original evidence, understand where interpretations differ, and continue without reading old chats.

Pi, Codex CLI, Claude Code, and a plain terminal can all use the same graph. Use `mrea put` to record plans, questions, observations, and judgments; `mrea show` to inspect original evidence and incoming references; and `mrea find` to search notes or selected Git branches. MREA does not schedule experiments, infer permission, or require a background service.

## Language

The skill replies in your preferred language and otherwise follows the language of your messages. It writes research notes, plans, reports, Markdown drafts, and handoffs between agents **in English by default**. Ask for another language or set a project convention to override that default. For example, you can discuss findings in Chinese, keep the report in English, and quote the original Japanese log verbatim.

The CLI uses English for help, messages, and status labels. It stores the text you provide without translating it. Existing notes and attachments need no migration. Searches match case-sensitive substrings, so try the terms used in the original records as well as their English equivalents. JSON keys are unchanged; scripts comparing the previous Chinese status labels or messages need to account for the English wording.

## Quick start from source

Run from the repository root on Linux with uv, Git (tested with 2.43), and access to Python 3.13 and the dependencies. On Miyabi, use a compute node.

```bash
uv sync --locked --python 3.13
uv run mrea --help

demo=$(mktemp -d)
export MREA_HOME="$demo/records" MREA_ACTOR=B
mkdir "$MREA_HOME"
printf 'Predefined criterion: error ratio at most 0.80.\n' > "$demo/plan.md"
note() { uv run mrea --json put "$@" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])'; }
p=$(note plan 'Evaluate a low-rank candidate' --file "$demo/plan.md")
o=$(note observation 'None of the six settings met the criterion' --about "$p@1")
uv run mrea put question 'Why do single-step and multi-step results disagree?' --from "$o@1"
uv run mrea put judgment 'Stop testing this candidate' --based-on "$o@1"
uv run mrea show "$o"
uv run mrea find low-rank
```

For a real project, create a persistent shared directory outside all worktrees. Document its **absolute path** and each participant's actor name in the research repository's standing instructions, such as `AGENTS.md`. Supply these values on every invocation. `put` requires a nonempty `MREA_ACTOR`; reads do not.

The first write accepts an empty directory or one containing only `sources.toml`. Initialization requires a writable parent directory on the same filesystem. The store becomes visible atomically after the first successful write. Reads never create a store.

## Revisions and evidence

- `put plan|question|observation|judgment 'Text'` creates a note. Use `--about` for the subject, `--from` for a source or inspiration, and `--based-on` for evidence supporting a judgment. Repeat flags as needed. A bare ID is pinned to a specific revision at write time. Use `mrea --json put …` to check `home`, `created_store`, `by`, `id`, `rev`, `links`, and `changes`.
- `show ID` displays the latest revision and incoming references to all revisions. `show ID@1` selects the original text and direct links for revision 1. Both include revision history. Superseded or withdrawn requests are not current commitments.
- A judgment retains the observations it cited and their original sources. `show` also groups sources one hop away by ID, distinguishing sources added later from those retained or removed. Reports from a shared source are not independent replications. A matching seed alone does not establish a common source.
- `find [substring] [--kind observation] [--by E] [--from ID@1]` searches current revisions. `--source` is an alias for `--from`; either can also match part of an attachment's source path. Withdrawal does not delete notes. Warnings reflect the current withdrawal state.
- `put ID@1 'Revised text'` appends a revision without moving incoming references. Attachments and links carry over; additions are deduplicated. To replace a relation, use `put ID@2 --clear based-on --based-on OTHER@1`. You can clear `about`, `from`, `based-on`, or `files`. Review the differences before retrying a conflicting edit.
- `put ID@3 --withdraw 'Misaligned inputs'` withdraws the entire note. Ordinary edits do not restore it. To undo a mistaken withdrawal, use `put ID@4 --restore`.
- `--file PATH` resolves from the current directory; `--git COMMIT:PATH` resolves from the Git root. Each attachment is limited to 4 MiB. `show` verifies BLAKE2b checksums, prints UTF-8 text, and gives the stored path for binary files. For large datasets, attach a small manifest with the actual code and configuration, output locations and checksums, resource use, failures, retries, and deviations. Identify missing materials explicitly.

## Share records between two terminals

Run the following setup in both worktrees, substituting the same absolute paths. If the standalone CLI is installed, you can replace `uv run --project "$plugin" mrea` in the function with `mrea`.

```bash
plugin=/absolute/path/to/make-research-easy-again
records=/shared/project/records
research() { MREA_HOME="$records" MREA_ACTOR="$actor" uv run --project "$plugin" mrea "$@"; }
```

1. **Terminal E:** `actor=E; research --json put observation 'Seed 0 snapshot at step 1280'`. Keep the returned ID.
2. **Terminal F:** `actor=F; research find snapshot`. Substitute the actual ID in `research put plan 'F to E: Please retain until F explicitly releases it. Awaiting confirmation.' --about ID@1`.
3. **Resume without a host:** Close both terminals, open a new one, and repeat the setup. Run `actor=E; research find snapshot`, then `research show ID` to check requests, registrations, and releases across revisions. Compare with `research show ID@1`. Before cleanup, check the latest manifest, jobs, and user instructions. A release by F does not release E-LM's dependency.
4. **Optional notification:** Save first, then send a confirmed idle E session a message such as “F requests retention of snapshot 1280, pending your confirmation. See REQUEST_ID@1.” If delivery fails, provide that copyable reference instead of retrying automatically. Record proposals separately from actual results. Cite the original result directly when deciding to reuse it. See the [shared skill](skills/mrea/SKILL.md).

## Check evidence across branches (optional)

Start with `git grep -n peak main research/e research/f -- docs/` and `git show main:docs/a.md`. To reuse search scopes, create `$MREA_HOME/sources.toml`:

```toml
repo = "/project/main"
authority = "main:docs/resources.tsv"
[read]
A = ["main:docs/a.md"]
E = ["research/e:docs/e.md"]
F = ["research/f:docs/"]
```

`research find --files peak` searches committed text only in the listed scopes. End directory paths with `/` to search Markdown files recursively. Check the files searched, missing items, headings, and line numbers. No matches in those files does not mean no evidence exists elsewhere. Pin the original with `research put observation 'Steps 41–64, layer 5' --git COMMIT:docs/a.md`. Without `repo`, MREA uses the caller's repository.

The resource register specified by `authority` is displayed separately, regardless of the keyword. Queries do not switch branches or refresh the index. If the branch is not checked out, the register is unreadable, or it has uncommitted changes, current authorization is unverified. Even an exact match with the commit does not grant new authorization.

## Build and install plugins

```bash
uv run --locked python scripts/build_plugins.py
# Copy the entire dist/<host> directory, including hidden files, to a permanent location.
# Run the following in that directory. This example uses the Pi package in place.
cd dist/pi
uv tool install --python 3.13 -c constraints.txt ./*.whl
export PATH="$(uv tool dir --bin):$PATH"
mrea --help
```

Each package contains the same wheel, runtime constraints, and skill, plus a host-specific `README.md`. Install the CLI once per version; add `--force` to `uv tool install` when updating. Launch each host with the PATH above. Run the installation commands from that host's package directory.

| Host (tested version) | Install | Invoke in a new session | Uninstall |
| --- | --- | --- | --- |
| Pi 1.10.0 | `pi install "$PWD"` | `/skill:mrea` | `pi remove "$PWD"` |
| Codex CLI 0.177.4 | `codex plugin marketplace add "$PWD"`, then `codex plugin add mrea@mrea-local` | `$mrea:mrea` | `codex plugin remove mrea@mrea-local` |
| Claude Code 2.1.346 | `claude plugin marketplace add "$PWD"`, then `claude plugin install mrea@mrea-local` | `/mrea:mrea` | `claude plugin uninstall mrea@mrea-local` |

To update, replace the package contents in place. In Pi, run `/reload`. For Codex, remove and re-add the plugin. For Claude Code, run `claude plugin update mrea@mrea-local`. Start a new session. Removing one plugin leaves the shared CLI and research store intact. Only run `uv tool uninstall make-research-easy-again` when no host needs it.

For offline CLI installation, preinstall Python 3.13 and supply dependency wheels for the target OS and architecture. On a matching machine with internet access, run `uvx --python 3.13 pip download --only-binary=:all: --no-deps -r constraints.txt -d wheels`. Copy the wheels and add `--offline --no-index --find-links /absolute/path/to/wheels` to the installation command. This does not make hosts or cloud models available offline.

## Recommended skills (optional)

The default build includes only `mrea`. For the same plugin with four additional skills, run
`uv run --locked python scripts/build_plugins.py --recommended` and install from
`dist/recommended/<host>` **instead of** `dist/<host>` using the commands above. Both builds
use the same plugin name and store. When switching, replace the whole package rather than
merging directories. Check for conflicting project-local skills of the same name.

| Skill | When to use it |
| --- | --- |
| [research-plan](skills/research-plan/SKILL.md) | Design a study, rehearse success and failure, and estimate costs. Includes a [worked example](skills/research-plan/references/execution.md). Does not start work. |
| [research-launch](skills/research-launch/SKILL.md) | Dispatch or resume a team with a multi-agent tool you select. If none is specified, the agent asks before dispatch. |
| [research-launch-herdr](skills/research-launch-herdr/SKILL.md) | Use Herdr directly from a Herdr-managed pane. This is an alternative to generic launch, not another step. |
| [research-closeout](skills/research-closeout/SKILL.md) | Reconcile results and hand off evidence, even for a partial study. Archiving does not authorize cleanup. |

Use any entry point independently. For example, in Pi use `/skill:research-plan` to design a comparison or `/skill:research-launch-herdr` to execute an existing authorized plan. Neither launcher installs collaboration tools or grants permissions. Solo work needs neither launcher.

## Verification and limits

- Run `uv run pytest -q` from the repository root. The suite installs all three packages with separate tool directories and empty caches. It uses the network by default; set `MREA_WHEELHOUSE=/absolute/path/to/wheels` for offline installation tests. Tested on Miyabi `mg0048` with Linux aarch64, uv 0.11.26, Python 3.13.13, LatticeDB 0.19.0, and NumPy 2.5.5.
- After building, run `uv run --locked python tests/hosts.py` with all three hosts installed and loopback networking and tool execution permitted. The test uses a temporary HOME, real hosts, local marketplaces, a standalone CLI, and a temporary shared store. A local fixture returns a tool call only after receiving the skill body. It checks writes, reverse lookups, and continuity after removing Pi. It does not test cloud sign-in, automatic skill selection, or whether a model follows the language policy. See the [acceptance notes](plan/04-plugins.md).
- Same-node tests on `/tmp` and `/work` (Lustre) covered reads, writes, concurrent processes, rollback, and reopening after an uncommitted process was killed. The store lock times out after 10 seconds. **Cross-node concurrency is unverified. Keep writers on a single verified node.**
- The store uses schema version 1. For backups, stop writes and copy all of `MREA_HOME`, including `store/`, attachments, and configuration, not just the graph file. Unknown versions are rejected without automatic migration. If offline, a write fails, or its outcome is uncertain, save a Markdown draft and check `find` or `show` before retrying. Do not empty a damaged store. An interrupted first write may leave a `.mrea-init-*` directory in the parent; it is not a published store.
