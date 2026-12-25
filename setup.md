# Setup

Use macOS, Linux or a Linux distribution inside WSL. Install Python 3.10 or
later with `venv`/`pip`, Git and Bash. Native Windows does not run the POSIX
runtime. In WSL, install and run the tools inside Linux; keep source and state
on the Linux filesystem and enter Linux paths in the UI.

The standard install includes the Python `mcp` extra and a public web
search provider. Run `python examples/builtin_web_search.py "Python zip strict"`
to try it without credentials. Simple and Research can use the same profile
for explicitly public tasks with omitted documents. The independent Echo test fixture uses Node 24.
Setup and smoke-test commands are in the MCP module (`docs/modules/mcp.md`)
and tester instructions (`docs/temporary/investigations/2026-11-18-mcp-tester-handoff.md`).

For the bundled cloud senior preset, install and sign in to Codex on the
same host. For the bundled Haiku worker preset, configure Anthropic credentials.
A real local server can replace the stand-in. Install the target project's own
check tools; the bundled PolyInference UI needs no frontend build.
For native Codex on Linux or WSL, put `bwrap` on PATH if the Codex CLI
installation has no bundled bubblewrap helper. See `docs/guides/codex-login.md`.

The general-agent chat workspace also needs no frontend build. Prepare a
copy of `examples/general-agents.v1.json` with your inference endpoints and
use `polyinference workspace CONFIG`. See `docs/guides/ui.md`.
Scheduling is included and starts with the workspace and new `run-agents`
batches. No additional daemon or account is required. To run saved chat
routines on a server without a listener, stop the workspace, then start
`python -m polyinference.scheduler CONFIG` with the same directory and launch
flags. Use one writer per directory. The provider and scheduling examples
in `docs/modules/scheduler.md` include the debug switch and recovery procedure.

Linux supports the optional bubblewrap command backend. On macOS, explicitly
choose the trusted backend if you authorize host commands. Read the provider
guide before launching a configuration that makes paid requests.

- [Install PolyInference](docs/guides/install.md)
- [Provider setup](docs/guides/setup-providers.md)
