---
name: research-launch-herdr
description: Launch or resume a research team with Herdr when the user selects Herdr or invokes this skill. Not for generic launch requests, planning, progress checks or cleanup.
---

# Launch with Herdr

This entry point selects **Herdr** by default. Do not ask for another tool. Follow the [shared launch procedure](../research-launch/SKILL.md) with the tool choice resolved; read it as guidance, not as a second invocation. Use the following steps for its dispatch and recovery operations. Respect host permissions and the local `herdr` skill when available.

## Verify the current session

Run `test "${HERDR_ENV:-}" = 1` first. If it fails, stop without inspecting or controlling any Herdr session. Report that launch needs a Herdr-managed pane. If the CLI is unavailable, leave the assignment unsent. Do not fall back to another launcher.

Check `herdr --help`, `herdr agent`, `herdr tab` and `herdr pane` for installed syntax. Inspect `herdr agent list`, `herdr tab list --workspace "$HERDR_WORKSPACE_ID"` and `herdr pane list --workspace "$HERDR_WORKSPACE_ID"`. Match actual workspace, pane, agent, working directory and assignment, not position or labels alone. Identify the coordinator's return address. Reuse a verified active assignment instead of starting it again.

## Start only missing, ready workers

Choose an authorized working directory and unique live name. Resolve the agent kind and any model settings from user or project choices and installed capabilities. Isolate conflicting writes. Execute each step separately and inspect its result before continuing:

```sh
herdr tab create --workspace "$HERDR_WORKSPACE_ID" --cwd "$tree" --label "$label" --no-focus
```

Take `pane` from the returned `result.root_pane.pane_id`, not the focused pane. Verify the new shell is available before starting a worker.

```sh
herdr agent start "$name" --kind "$kind" --pane "$pane"
herdr agent get "$name"
```

Confirm the expected occupant, environment and readiness. Include verified contact handles in the saved brief. Only send to the intended `idle` or `done` worker:

```sh
herdr agent prompt "$name" "$brief"
```

Submission is not proof of a started turn or completed research. Verify activity or a matching result. On timeout or uncertain startup inspect the existing pane and agent before any retry. Do not answer approval dialogs, interrupt busy workers or assume an unknown state means exit.

## Hand off

Save the evidence first. Recheck the recipient with `herdr agent get` before sending a single directed prompt with the event, requested action and record reference. If busy or unreachable, retain the pending handoff and next opportunity to deliver it. On resume reconcile live identities with saved assignments; names can be reused. Neither `done` nor a handoff authorizes closing tabs or deleting work.
