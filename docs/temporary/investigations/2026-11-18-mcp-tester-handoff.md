# Verify PolyInference MCP on feature/mcp

2026-11-18. Engineering implementation on the working tree based on
`66a9bd33`. Use `docs/modules/mcp.md` for the shipped interface and
`design-docs/simplified-os/boundary/mcp.md` for the acceptance matrix.

## Start with credential-free verification

Run from the checkout in Linux or WSL. The Everything peer needs Node 24
on PATH. The Python CI lock targets Linux x86-64 and Python 3.10.

```bash
python3.10 -m venv .venv-mcp
. .venv-mcp/bin/activate
python -m pip install --only-binary=:all: --require-hashes \
  -r tests/fixtures/mcp-everything/requirements-linux-py310.txt
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
npm ci --prefix tests/fixtures/mcp-everything --ignore-scripts
POLYINFERENCE_MCP_FIXTURE_REQUIRED=1 python -m pytest -q \
  tests/test_mcp_everything.py tests/test_mcp_transport.py
```

In the engineering checkout, `.venv-mcp` and the fixture's `node_modules` are
already installed. The verified Node 24.22.1 binary is under
`.cache/mcp-node/node-v24.22.1-linux-x64/bin` in that checkout. A fresh
checkout uses the commands above. The base-install check uses a separate
test environment with only `.[test]` and runs `tests/test_mcp_base_install.py`.

The local suite uses real stdio and loopback HTTP against Everything for Echo.
It also uses scripted inference and a controlled HTTP peer to inspect
classification, capacity, replay and failure behavior. A test run with a
missing Echo fixture fails when the environment switch above is set.

Engineering observed 175 passing MCP and adjacent runtime tests. The final
39-test focused rerun covered both transports and OS lifecycle. The installed
CLI completed the scripted Simple search in single and batch mode, then
returned the saved batch answer with zero new model requests.

## Run Simple with your inference endpoint

1. Copy `examples/mcp-search.v1.json` to a private config. Set the absolute
   executable and script paths. Set your model and chat base URL, and choose
   a fresh `state_directory`. Supply any model credentials in its environment.
2. Run `polyinference run-agents CONFIG examples/mcp-search-batch.json`.
   The search peer itself needs no account or API key. Expect the answer to
   cite `fixture/field-guide` and report an opening time of 09:00.
3. Rerun with the same config and batch. Compare the answer and retained
   `mcp/call/` receipt. The replay should issue zero tool POSTs or stdio calls
   and zero new inference requests for this completed invocation.

For deployment qualification, replace the fixture with the approved tenant's
server, set a fresh state directory and pin its actual input and output
schemas, grants, physical pool and authentication references. Use a read-only
synthetic request first. The deployment operator supplies the live endpoints
and credentials. Checkout examples in the tests use synthetic effects.

## Independent acceptance

Use exact-source results from the tested working tree or commit. The controlled
reply-loss tests exercise retained uncertainty across reopen. Run actual
coordinator kill tests at enqueue, claim, server mutation and receipt delivery
to qualify all crash windows. Capture the receipt, remote write count,
`mcp/pool/` holders and `permit/mcp-external/` owners after each reopen.
Check stateful child working directories and remote memory/cookies against
the deployed server. Qualify file writes, named checks and output delivery with
real workspace grants. Keep live-provider results and scheduler suspension
qualification separate from the local fixture evidence.
