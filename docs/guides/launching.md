# Launch the local UI

## V2 workspace

From the checkout in WSL, Linux, or macOS, run:

```bash
./scripts/launch-v2.sh
```

The [launcher](../../scripts/launch-v2.sh) serves the v2 chat and monitoring UI
at [localhost:8766](http://localhost:8766). One OS kernel hosts the workspace's
independent chats and launches Codex app-server on demand. Haiku handles the
simulated local binding with two inference slots. Complete the project install,
Codex ChatGPT sign-in and Anthropic key setup first (`setup.md`).
For eligible messages with **Allow public web search** checked, the launcher
defaults to ChatGPT Search MCP. Install the Search extra and enroll the
dedicated browser session first (`docs/guides/chatgpt-search-mcp-setup.md`).
Set `web_search_provider` to `exa` in a custom configuration to use Exa.

Pass your existing configuration to reuse its state and optionally pass a port:
`./scripts/launch-v2.sh CONFIG 8766`. The default configuration is
`examples/general-agents.v1.json`. Press Ctrl+C in the terminal to stop the server.
Use the original launch configuration when restarting with queued or unsettled
work. The configured worker, endpoint and run-budget bounds apply across those chats.
To use a real local model, run `polyinference workspace CONFIG --port 8766`
with its configured endpoint. See `docs/guides/ui.md` for workspace controls.

For multiple models, point this command at a routing configuration with a
fresh state directory. Start the local engine named in that configuration
first. Use one native Codex account for aliases that share a subscription.
To check usage before sending anything, open **OS Monitoring** and inspect
the subscription window and observation time. See `docs/modules/scheduler.md`
for model groups, account setup and behavior while the reading is pending.

Scheduling starts with the workspace. A closed tab does not stop the server.
To run the same queue without a web server, stop that owner and launch
`python -m polyinference.scheduler CONFIG`. Keep any `--sim-haiku` and
`--web-search-provider` overrides identical. Use `--once` to process due
work and return once idle. It waits for known quota resets. If the remaining
work needs new account evidence or offline reconciliation, it reports
that on standard error and leaves those turns for the next owner.
Reopening either owner checks for missed work.
For an isolated direct-mode diagnosis see `docs/modules/scheduler.md`.

The coding console uses `ui --sim-batch N` for its Haiku worker slots.
Both examples use GPT‑6.1 Sol through the ChatGPT Codex login for Cloud.
See `docs/guides/cloud-codex-default.md`.

## Coding console

From the PolyInference checkout, with the virtual environment active and credentials
loaded:

```bash
polyinference ui
```

The coding UI cloud agent uses a 1800-second warning threshold and inherits
cloud_agent_timeout_interrupt=false; presets and endpoint profiles do not enable
interruption. Explicit caller configuration may still select true.

Plain `polyinference ui` reads optional machine preferences from
`$XDG_CONFIG_HOME/polyinference/ui-defaults.json` (default
`~/.config/polyinference/ui-defaults.json`). The JSON object accepts only `local`
(a complete endpoint), `local_token_limits`, `max_workers`, `local_strata_config` and `local_strata_profile`.
The endpoint replaces the Haiku preset, including its credentials. Strata paths
resolve relative to this preference file. This machine's 128K coding preset uses
114688 input (112K) plus 16384 output (16K) tokens, with local.max_inflight and
max_workers both 1. Output includes reasoning. This prioritizes repository/tool
context while retaining room for edits; it is a starting preference, not a measured optimum. Set local_strata_profile to a saved Strata profile name to start its
engine automatically before the UI opens. Its launch JSON must use the matching
context and parallel=1, batch_groups=1. Machine preferences retain the project picker and grants.
Explicit `ui --config` bypasses them; saved-run Resume retains its saved settings.
`--sim-batch` applies afterward and selects remote Haiku for a declared local endpoint,
even when Strata uses the Anthropic wire protocol, selecting the Haiku 96000-input/32000-output
pair. Already configured remote Anthropic endpoints retain their explicit pair. Invalid preferences fail visibly.
These are coding-application preferences; generic OS defaults remain unchanged.
With local_strata_profile and a declared loopback local endpoint, UI startup reuses
a ready engine or starts a stopped profile and waits for generation readiness.
Strata is found on PATH or at ~/.local/bin/strata. The UI checks live model/context/
slots, reports failures, and never restarts a mismatched or failed engine. A startup
already in progress is awaited. A changed live launch config requires stopping that
profile first. Without this setting, start Strata separately. Explicit remote
simulation skips automatic startup. Preparation precedes saved-run restoration;
Resume still retains saved settings. A runtime started by this UI is tied to its
process with Strata's --die-with-pid watcher. Normal exit, Ctrl+C, SIGTERM and
terminal SIGHUP also stop the captured owner/instance; startup failures clean up
before opening HTTP. SIGKILL cannot run Python cleanup, so Strata detects process
death and stops its server/engine tree. New instances use a 10-second drain budget,
followed by Strata's bounded termination handling; release need not be immediate.
A ready/starting runtime reused from another launch is not adopted or stopped;
reuse does not extend the original owner's lifetime.
Cleanup failures are printed; guarded stops never fall back to killing a port or
profile replacement. A later UI launch starts its stopped profile again.

Open **[http://localhost:8765](http://localhost:8765)** in your browser. On Windows,
the browser can connect to the backend running inside WSL. Keep the terminal open.
The server binds to `127.0.0.1`; it is intended for use on your own machine.
For this server's new runs, `polyinference ui --sim-batch 2` selects two workers
and remote Haiku inference slots, with matching context reservation. N is 1..16.
It overrides the legacy capacity environment variable for this invocation only.
The launch/UI label names the effective model and limits; Start run still requires
an objective/project and a nonempty referenced credential. See
simulation details (`codex-haiku-setup.md`) before interpreting concurrency.
To add opt-in latency/fault controls before Start, use `polyinference ui
--sim-inference`; see the three modes and their limits (`docs/guides/sim-inference.md`).
Without this flag, ordinary launches retain their existing behavior and UI.

For later launches:

```bash
cd ~/projects/polyinference
source .venv-linux/bin/activate
polyinference ui
```

Use `polyinference ui --port 8766` and open `http://localhost:8766` if the default
port is occupied. After the active run settles, **Ctrl+C** stops the foreground
server. Closing the browser tab does not stop the server or its run. Stopping the
backend during work is an interruption, not a graceful pause/cancel feature.

Next: First run (`docs/guides/first-run.md`) · Project runs (`docs/guides/projects.md`).
