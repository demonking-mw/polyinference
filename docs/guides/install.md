# Install PolyInference

Run the commands in **Bash** on macOS, Linux or WSL. On macOS, install Python 3.10+
and Git using your preferred package manager; skip the Ubuntu package commands.
`bubblewrap` execution requires Linux; use explicitly enabled `trusted` commands
on macOS. Codex uses its own platform sandbox for native jobs.



## Install the application

On Ubuntu/Debian, install the system prerequisites if needed:

```bash
sudo apt update
sudo apt install -y git bash curl python3 python3-venv python3-pip
```

Clone and install:

```bash
mkdir -p ~/projects
cd ~/projects
git clone https://github.com/demonking-mw/polyinference.git
cd polyinference
python3 -m venv .venv-linux
source .venv-linux/bin/activate
python -m pip install -e '.[mcp,test]'
polyinference --help
```

The `test` extra includes pytest and Ruff, useful for testing the implementation
and for the UI's suggested Python check. A runtime-only installation can use
`python -m pip install -e '.[mcp]'`. Direct dependencies are pinned in
[pyproject.toml](../../pyproject.toml); [requirements.lock](../../requirements.lock) records the
complete tested environment. To reproduce those transitive versions, install
`python -m pip install -r requirements.lock` before the editable installation.

Try public web search with `python examples/builtin_web_search.py "Python zip strict"`.
For a minimal environment without MCP use `python -m pip install -e .`
and leave built-in search disabled. The explicit ChatGPT Search synthetic
enrollment uses the MCP extra and needs no Chromium. The optional
`chatgpt-search` extra supplies Playwright for browser-session deployments.
Install it with `python -m pip install -e '.[mcp,chatgpt-search]'`.
On Linux and WSLg, `polyinference search setup CONFIG` uses regular Google
Chrome for manual sign-in. If setup returns
`chrome_required`, install Google Chrome in that Linux environment. Live
Linux enrollment reuses the sign-in profile by attaching Playwright to a
headless Chrome process over a loopback CDP endpoint (`docs/modules/mcp.md`).
Node 24 and the test-only lock under
`tests/fixtures/mcp-everything/` are for the independent Echo fixture.
The ordinary runtime install can open configurations that omit `mcp`.



Next: Codex login (`docs/guides/codex-login.md`) and Anthropic credentials (`docs/guides/anthropic-key.md`), then launch (`docs/guides/launching.md`).
