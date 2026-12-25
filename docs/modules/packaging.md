# Packaging and repository hygiene

| File | Responsibility |
| --- | --- |
| [pyproject.toml](../../pyproject.toml) | Python version/dependency pins, setuptools packages/UI assets, CLI entry point, pytest and Ruff configuration. |
| [requirements.lock](../../requirements.lock) | Recorded tested transitive Python environment. |
| [.gitignore](../../.gitignore) | Exclude credentials, caches, builds, generated projects, runtime state and local Obsidian preferences. |

The wheel packages `src/polyinference`, including the coding console assets
`ui.html` and `ui-monitor.js` and the chat workspace's `ui-workspace.html`,
`ui-workspace.css` and `ui-workspace.js`. The scheduler package owns
`scheduler/web/scheduler.js` and `scheduler/web/scheduler.css`. The workspace
omits those assets and their controls when direct mode is selected.
Documentation/navigation tooling runs from the checkout and is not a runtime
service or dependency. No frontend build is required for the local UI.

The optional `mcp` extra adds the pinned MCP wire SDK and JSON Schema
validator. The independent Everything fixture and its lock are test inputs.
See `docs/modules/mcp.md`.

Version intentional source and evidence. Keep generated project experiments in
`testing/`, implementation checks in `tests/`, and runtime state in ignored
`.polyinference/`. Ignore rules do not establish source authority or override
tracked/granted file protection.

Use the installation guide (`docs/guides/install.md`) for environment reproduction
and checks (`docs/testing.md`) for wheel validation. After dependency, asset or
packaging changes, update setup, this guide, related settings docs, navigation
and `development-docs/FIXES.md` in the same task.
