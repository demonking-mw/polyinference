# Concurrent workspace qualification

Started 2026-11-24 12:23 Toronto (17:23 UTC). **Testing completed at
21:49 Toronto on November 24.** Three active periods totaled approximately
two hours and ten minutes, excluding pauses. Source is the dirty
`feature/mcp` checkout at `092c859738046a32f517ce7d50ab679ff4b2a4eb` including
the uncommitted FIX-0265 implementation. Preserve the existing checkout and
all historical state. Only test scripts and documentation may be edited.

## Start here after a handoff

The checkout is `/home/mawa/projects/polyinference` in WSL Ubuntu-22.04.
All evidence paths below are relative to `testing/qualification-20261124/`
unless stated otherwise. That directory is Git-ignored and is available on
this machine. The test programs and this note are in the working tree.
The user confirmed that working ChatGPT MCP routing should be left alone.
The third session completed the broad suite, the matched reader trials
and the uninterrupted 93-minute run. The latest results are below.
The final section lists retests after an owning change. The intervening
restart plans are historical. The reason for the earlier WSL restart
is unverified. No live provider call needs replay.

**Qualification decision.** Standalone scheduler design work can use the
verified admission and isolation cases. Hold integrated readiness sign-off.
An unresolved head can keep 64 expired inputs in the queue through restart,
and normal simulated-local coding workers sent a parameter Haiku rejected.
Both failures occurred in the tested working tree. The same temperature
also broke the coding console's endpoint test. The cloud-only coding
control completed both repairs and passed both independent checks.
The controlled ChatGPT POST 503 still releases uncertain capacity.
No production implementation changed.

### Latest results by user workflow

| Workflow | Result | Evidence under the qualification directory |
| --- | --- | --- |
| Sustained concurrent operation | 32 waves over 93 minutes, 192 distinct correct answers, 256 accepted submissions, exactly 192 physical calls, successful history pagination and zero outstanding holds at every drain. Independent readback matched every persisted answer and submission receipt. | `soak-resume2/waves.jsonl`, `soak-resume2/peer.jsonl` and its workspace database |
| Independent users and same-chat follow-ups | Manual stockroom and support answers correct. Two scripted desks queued live follow-ups before either head completed and each received its own code. | `manual`, `burst1`, `followups1` |
| Operator using the browser | Nine existing browser checks passed. Twice, four concurrent arrivals made four previously loaded choices disappear. Selecting and reading the old invocation still worked through its saved ID. | `chromium.xml`, `history-browser2.xml` and its screenshots |
| Research and source handling | Live public runs used ChatGPT; two of three final answers misdescribed evidence. Both identical private prompts returned only their own document. Two further live CLI tool round trips passed. | `research1`, `search1`, `same-document1`, `cli-live2.xml` |
| Simulated local inference and coding | Raw two-slot pacing and bounded retry passed. Default coding workers and console readiness failed on Haiku HTTP 400. Cloud coding control passed both independent checks. | `pace1`, `buggy-retry1`, `coding-slow1`, `coding-control1`, `readiness1`, `coding-cloud1` |
| Restart, admission and uncertainty | Four workspace crash cut points, simulator crash retention, shared budget and ordinary duplicate input passed. Expired followers still block independent submissions after restart. The ChatGPT POST 503 fixture released uncertain capacity. | `crash-four1.xml`, `sim-crash2.xml`, `recovery-budget2.xml`, `expiry-repeat.xml`, `slow-mcp1.xml` |
| Scheduling and observation | At two resident workers, a busy local lane delayed a chat assigned to a free cloud lane. Three dashboard clients raised monitor p95 to 1.856 s from 0.080 s. | `lane-wait2.xml`, `watchers-control2`, `watchers2` |
| Broad compatibility | 917 passed, four failed, two skipped and three expected failures. Both skips passed separately with their prerequisites. | `full-resume2.xml`, `setup-npm2.xml`, `cli-live2.xml` |

### Historical restart plan after the 20:07 pause

| Priority | What is settled | Next action and completion criterion |
| --- | --- | --- |
| 1. Shared admission | `dense1` completed 20 waves, 120 unique calls and history pagination. `soak-resume1` stopped after 7 of 32 waves, with 42 correct answers, 56 acknowledgements, 42 peer entries/exits and no holds at those drains. | Run a fresh 32-wave soak for 93 uninterrupted minutes. Require its final `verified` row. If less time is available, report a bounded trial separately. Never combine interrupted runs for an endurance pass. |
| 2. Observer load | `watchers1` drained 29 of 50 waves, 174 correct chats and 232 acknowledgements. All 174 physical peer calls exited. Across the three readers, index-plus-monitor p95 was 3.44–3.69 s and maximum 5.49 s. The UI refresh interval is 1.6 s. Last drain took 3.75 s for monitoring and its slowest send acknowledgement was 1.84 s. | On an otherwise idle host compare zero versus three readers with identical waves and intervals. Record reader percentiles, acknowledgement latency, disk headroom and final peer counts. Run the broad suite separately to remove that confounder. Timing here establishes user-visible delay under combined load; it does not establish the cause of the restart. |
| 3. Broad regression | The resumed run reached at least 85% in console output, but wrote no final `full-resume1.xml`. Three failures reproduced by name in `drift1.xml`, two Everything transports passed on Node 24 in `everything24.xml`. The interrupted first run has a different XML and counts. | Run the complete suite with Node 24 and installed Chromium. Save final XML and classify each failure and skip. Use final XML for totals. |
| 4. Release blockers | The same two queue-expiry probes failed twice across sessions. Local coding failed with and without synthetic faults, and coding-console readiness independently failed. The ordinary cloud coding control and the CLI readiness comparison passed. | After an owning implementation change, rerun the two named expiry tests, default two-assignment coding trial, and `--readiness`. Require a fresh 202 after expiry with the original uncertain hold intact, both coding checks passing, and both readiness paths succeeding. Also rerun the ChatGPT 503 fixture before relying on release of an ambiguous external write. |
| 5. Already covered | Four abrupt process cuts passed in `crash-four1.xml` (claim, peer received, effect saved, answer saved). Budget persistence, stale context, failed-chain isolation, two-desk live follow-ups, one/three-slot MCP contention, three-minute tool wait, and seeded simulator retry have artifacts below. | Start with these receipts. Repeat only for changed pins or to verify a fix. For future Research output changes, check the substance of the answer against the actual tool text, including whether the reply falsely claims evidence is missing. Keep the public ChatGPT route in place. |

Run from the WSL checkout **after testing is resumed**. Each command writes
to a new evidence name. If that name already exists, pick a new suffix.
Run the first three commands that launch tests separately for comparable
timings. A new uninterrupted soak requires its full 93-minute window;
the fresh worker should record the time available on resumption.

```bash
cd /home/mawa/projects/polyinference
Q=testing/qualification-20261124
PY=.venv-mcp/bin/python
$PY -u tests/workspace_qualification_soak.py "$Q/soak-resume2" --waves 32 --interval 180
$PY -u tests/workspace_qualification_soak.py "$Q/watchers-control2" --waves 50 --interval 8
$PY -u tests/workspace_qualification_soak.py "$Q/watchers2" --waves 50 --interval 8 --readers 3
PATH="$PWD/$Q/node24-fixture/node_modules/node-linux-x64/bin:$PATH" WORKSPACE_BROWSER_EXECUTABLE="$HOME/.cache/ms-playwright/chromium-1194/chrome-linux/chrome" $PY -m pytest -q -ra -o tmp_path_retention_policy=failed --junitxml="$Q/full-resume2.xml"
```

Keep the three inputs `waves.jsonl`, `peer.jsonl` and each
`reader-*.jsonl` together. At a checkpoint record the latest accepted
wave and latest drained wave independently. New live provider tests use
the existing test harness and a new state root. Preserve the earlier
fixtures and the shared Search enrollment. The earlier operator log,
first-pause plan and resumed ledger follow in chronological order.

## Operator log (UTC)

- 17:23–17:25. Reviewed the complete fix ledger, onboarding, tree, ownership,
  UI launch and monitoring guides. FIX-0265 reports fixture/browser coverage
  and explicitly leaves live concurrency open. WSL has a Codex login, a
  nonempty Haiku key and installed Playwright browser binaries. No listening
  workspace was present. Those observations do not establish provider health.
- Plan: start a fresh loopback workspace on 18766 under
  `testing/qualification-20261124/manual`. First act as a stockroom clerk
  needing arithmetic, a support agent in a second chat, and an operator
  inspecting both while a follow-up waits. Record submissions, outputs and
  anomalies. Then use scripts for simultaneous independent users, same-chat
  races and receipts, private-document routing, mixed-role workers, explicit
  public search, overload, failure isolation, and restart/replay. Check
  durable evidence and actual overlap. Mark unexecuted cases individually.
- Resume by reading this ledger and checking the recorded session, port and
  state before restarting anything. Never replay an unconfirmed live effect.
  Target end around 19:23 UTC. No test has passed at this checkpoint.
- 17:25–17:26. Started a test-owned host (session 98521, port 18766).
  Use `.venv-linux/bin/python tests/workspace_qualification_host.py testing/qualification-20261124/manual 18766`
  for the same config after orderly shutdown. The earlier pipe-backed
  launcher config failed before startup because the CLI resolved its path.
  The helper now retains the config alongside the state. Project rules
  refreshed and read back in `AGENTS.md`.
- Manual browser, live Codex: stockroom turn `b292c0fa7ed84af8ad2a1d6240efe69f`
  returned “65 filters” for seven boxes of twelve less nineteen. Support
  turn `72e77589898d4e68b7e98362107478ef` returned “Your blue parcel will
  arrive on Friday.” The second chat was accepted while using the same host.
  Its previous-exchange follow-up `ee02715e73894c42a896accde0466e48`
  returned “Friday”. First support result arrived before the follow-up was
  submitted, so this did not test dependency on a running predecessor.
  OS Monitoring showed one journal, one in-flight cloud operation and two
  succeeded. View processes selected the correct stockroom worker. The
  narrow viewport screenshot showed the message field and send control in
  view. The scheduling field visually truncated “Unavailable”; its accessible
  name/value were intact. Script phase follows. Include both the Haiku local
  binding and opt-in slow/fault simulator per user clarification.
- 17:27–17:29. Authored the opt-in HTTP client. First preflight hit the
  trailing-slash index route (404, zero sends); corrected the tester. Six
  independent burst clients received 202 at 17:28:32.967–.989. One shared
  journal, up to two active invocations, observed simultaneous local/cloud
  reservations. The local binding was physically remote Haiku 5.5.
  Dispatch/warehouse/tutor answered LIME-27 Thursday, 87 bolts and 5×5=25.
  Supervisor gave 18 orange labels and Elm desk, Writer used Monday 09:30
  Cedar, and Research cited both synthetic documents for B7 and 14:35.
  Each inspection contained only its own process IDs. Inputs, request IDs,
  timestamps, replies, process attempts and reservations are in
  `testing/qualification-20261124/burst1/{manifest.json,events.jsonl}`.
- 17:29–17:31. Search enrollment status ready and free. Independent reader
  answered AZURE-81. Live ChatGPT Search Research
  `7c9a09adbc004acf93aaba009494f4df` completed with PEP 618 and the correct
  URL, then claimed “The recorded lookup returned no source content.”
  Read-only journal inspection found a succeeded, confirmed-stopped
  `web.search.chatgpt` call and two artifacts (603 and 578 bytes). The
  578-byte normalized answer includes the title, number, official URL and
  a provider citation marker. The Haiku extraction itself said only the
  query was returned, while referring to that citation marker. This is a
  semantic failure despite the automated term check passing. The returned
  answer was secondary evidence, not an independently retrieved PEP body.
  Inspect only the synthetic artifacts; preserve the shared Search ledger.
  Evidence in `search1` and `manual/state/shared-v2/state` under the same root.
- 17:31–17:33. Started a real coding-console run with two isolated QA helper
  repairs, fixed seed 1124, 100 shared simulated TPS, two slots, 8% incident
  probability. Run `0ea2f6a01c7d`, session 64267, evidence `coding-slow1`.
  Started the offline endurance script: 32 six-user bursts, two duplicate
  submissions per burst, 180 s between starts, through about 19:06 UTC.
  Evidence `soak1/{waves.jsonl,peer.jsonl}`. Wave zero passed. Keep the host
  alive; reread final peer totals, receipts, pagination and allocation peaks.
  First focused regression XML `component.xml`: 184 passed, ten skipped,
  three expected failures. Nine browser skips were an interpreter/browser
  version mismatch. Reran with the installed Chromium executable; inspect
  `chromium.xml` for final count. Full runtime regression also running,
  excluding documentation while this note and navigation are in progress.

The dirty source SHA-256 prefixes are `f6dc55cde8c9` (workspace),
`1a7e05e713dd` (host), `8d84a3545270` (store), `d73f0615ed8f` (general
adapter), `241d95a84b0a` (MCP), `22049890f2ce` (inference), `91ee0327fc55`
(processes) and `7a81fcb35672` (inference simulator).

## First pause checkpoint

- 17:34–17:38. Controlled lost-reply fixture left the original inference
  hold intact. With a 1.6 s original cutoff, an unrelated queued chat
  expired with zero processes, but the dependent turn behind the uncertain
  one remained queued. Reproduced twice. With 64 such followers, the same
  state reopened after all cutoffs and rejected a fresh independent input
  with HTTP 429. Exactly one call had reached the fixture. The workspace
  pump skips subsequent same-chat rows before it evaluates their cutoffs.
  Expiring unsent followers should not require releasing the first
  operation. See `edges1.xml`, `expiry-repeat.xml` and the explicit
  pytest probes in `tests/workspace_qualification_edges.py`.
- The healthy saturation control admitted 64 of 72 followers, rejected
  eight, replayed a prior acknowledgement while full, fenced a previously
  refused ID after confirmation, and drained 65 turns in order. Two clients
  racing an idle chat's same revision received one 202 and one 409, both
  with and without pinned context. These three probes passed.
- Coding simulation run `0ea2f6a01c7d` paused. Both independent behavior
  checks failed. Senior Codex created two distinct worker assignments.
  One injected unsent unavailability entered bounded retry. Both real
  worker submissions carried `temperature: 0.0` and received HTTP 400,
  `invalid_request_error`, “`temperature` is deprecated for this model.”
  This recurs outside the general-agent fix in FIX-0202/0203. Inspect
  `coding-slow1/outcome.json` and its console run's `state/records.sqlite`
  for the operation results and simulator decisions. Do not retry the
  exact paused provider calls. No fixture source repair was accepted.
- Four concurrent workspace Simple users all received their distinct
  expected tags. `local1/events.jsonl` shows two simultaneous local-binding
  reservations. Separate live lower-layer probe supplied no temperature,
  used seed 42, 12 shared TPS, two slots and zero injected faults. All
  three tags were correct in 44.94 s, peak two, with zero remaining
  occupancy and replay returning the same results and attempt records.
  See `pace1/{effective.json,progress.jsonl,outcome.json}`. These were
  remote Haiku calls with simulated local behavior; no physical GPU test.
- User questioned the Research provider. The original live run already
  used ChatGPT, so the user withdrew the proposed routing change. Fresh
  three-worker host with an explicit `chatgpt` setting: two public Research
  chats plus a private rehearsal-note chat in the same burst. Both public
  tool calls were `web.search.chatgpt`, `succeeded / confirmed_stopped`.
  Their extractor inputs contained separate call/result parts and 770- and
  665-byte result artifacts. The answers identified PEP 572 and `:=`,
  and PEPs 634/636 with official URLs. The latter still described the
  earlier search evidence as unavailable. The private reply cited
  rehearsal-note, MAPLE-FINCH and Lilac; it used corpus lookup. This proves
  the public and private routes diverged as intended. Compare exact
  prepared reporter inputs before attributing the wording to a layer.
  Inputs/receipts/replies: `research1`; journal: `research-host/state/shared-v2/state`.
- Browser fixtures rerun with the installed Chromium executable:
  **9/9 passed**, including two contexts, lost acknowledgement, attachments
  and small viewports. XML and PNGs are in `chromium.xml` and `chromium/`.
- Soak stopped after wave 2. **3 of 32 waves**, 18 unique turns, 24 POSTs,
  18 succeeded effects, no holds at any of the three drains. The last
  drain took 6 ms to inspect. Endurance, final peer count, final peak
  verifier and 100-row pagination were not reached. Preserve `soak1`.
- Broader pytest stopped at the user's request after 363.8 s. **658 passed,
  five failed, one skipped, three expected failures**; this is not a
  full-suite result. `full-runtime.xml` identifies the failing node IDs:
  missing `web_search_provider` in the settings reference, wire-schema
  mismatch, stdio Everything peer failed, HTTP Everything peer exited
  before readiness, and local token-pair persistence expected 4000 output
  tokens but saw 32000. Only the first diagnosis is specific enough to
  assign from this run. See the failure messages before classifying the
  others. The stdout cancellation warning followed the operator interrupt.
- Existing expected failures concern implicit Simple provider selection
  (two parameters) and classification/release after a ChatGPT POST 503.
  Do not induce a real external-write failure to verify the latter.

## Original plan at the first pause

Use a fresh suffix for **every** new output. Read the current project
instructions, this note and FIX-0266 first. Verify the dirty source pins
and free disk (about 1.6 GB on WSL at pause); private run evidence and
fixture credentials do not belong in Git. For each result record UTC time,
state root, prompt, invocation, receipt, expected/actual answer, physical
attempt counts, overlaps, final holds, and any limits on interpretation.

| When after resuming | User situation and method | What constitutes a pass |
| --- | --- | --- |
| Start immediately, parallel with the other checks | Restart the 32-wave, 93-minute loopback soak from **fresh** state with the command below. Six independent chats and two duplicate sends every three minutes. | Exactly 192 unique correct answers and 256 POST acknowledgements, correct replay, no cross-chat ticket, local/cloud peer peaks 2/1, zero holds at each drain, complete paginated inventory after 100 entries. Record timing growth and any missing terminal observation. |
| First 15 min | Read the five broad-suite failures. Run the failing node IDs from XML in isolation. For Everything inspect the lockfile, available Node/peer and CI command before assigning an owner. Compare generated contracts/settings read-only. | Separate prerequisite/setup failures from genuine runtime or docs drift. Preserve commands and actual diagnostics. |
| 10–30 min | Operator restarts during a claimed turn and after a loopback peer receives a request but before its reply. Use a test-owned subprocess and a gated TCP peer. Also reopen with mismatched config pins. | One physical send at most. Known-unsent work may resume; ambiguous work retains its original account/hold. A different config cannot dispatch; a follower cannot replenish budget or deadline. |
| 20–40 min | A writer spends a deliberately small shared allowance while another user's chat waits. Pin three same-chat follow-ups across failure, including one independent follow-up. Test Steer at completion and out-of-date context from another window. | Original per-turn deadlines and shared charges persist. Context-dependent failure is explicit, independent work proceeds when eligible, no duplicate or lost accepted message. After a fix, rerun both expiry probes before declaring queue capacity qualified. |
| 35–55 min | One slow read-only MCP caller, one caller on the same pool, one independent worker. Repeat at one and three resident slots and with a known tool error. Use a fixture for delayed/disconnected replies and the POST 503 case. | Verify one owner per resource, fair progress where capacity exists, zero inference reservations merely for tool wait, exactly one receipt and no replay of uncertain effects. |
| 50–70 min | Compare the successful normalized ChatGPT answer with the exact prepared extractor **and reporter** inputs for `search1` and `research1`. Compare a private-document control. If needed, use one new benign public comparison prompt. | Identify the first stage that loses or misdescribes evidence. Distinguish a missing source document from a missing tool reply. Provider routing stays as confirmed by the user. |
| 60–80 min | Local simulation: run the retained probe in `buggy` mode with a fixed seed, inspect physical attempts, actual usage, synthetic failure and replay. Compare a no-fault coding-console control only with fresh state. | Real HTTP rejection and deliberate simulation fault are distinguishable. Coding completion requires independent checks. A successful raw probe does not qualify the coding application. |
| 80–100 min | Finish or clearly delimit the broad suite; inspect late soak results, resource settlement and journal pagination. Update the note, owner tasks and final verdict. | Name the gates that passed, failed or remain untested. Give a separate decision on starting scheduler design versus integrating it with this host. |

### Commands for the next authorized session

From the WSL checkout, these commands launch new tests and **were not run
as part of pausing**. Set a new evidence directory name if it already exists.

```bash
cd /home/mawa/projects/polyinference
Q=testing/qualification-20261124
.venv-mcp/bin/python -u tests/workspace_qualification_soak.py "$Q/soak-resume1" --waves 32 --interval 180
.venv-mcp/bin/python -m pytest -q tests/workspace_qualification_edges.py --junitxml="$Q/edges-resume1.xml"
.venv-linux/bin/python -u tests/coding_sim_qualification.py "$Q/buggy-resume1" --probe buggy --bug-rate 25 --seed 1124
```

Run the soak in its own foreground terminal while other checks run. The
client's `observe` mode only reads a prior manifest and polls a matching
root; its burst/search modes create new live submissions. To inspect
completed runs offline, open SQLite with `mode=ro` and follow artifact
digests in the same run's `artifacts/` directory. Archived XML and JSONL
are enough to resume triage without starting either live host.

## Handoff documentation check

Project checklist read back in `AGENTS.md` on 2026-11-24. Test ownership,
investigation navigation, runtime/provider backlog and FIX-0266 are current.
Setup, usage, configuration and module contracts describe shipped interfaces;
the tests added no launch flag or application change. The existing
investigations graph group and reading routes cover this note. Documentation
generation and validation passed for 466 files, 226 notes and 225 note
links. Graph and reading-map validation passed for ten groups. Git
whitespace validation passed. These checks establish documentation
structure; the separate settings-reference failure remains open.

## Resumed campaign, 24 November, Toronto time

- 19:11. Verified HEAD, the eight recorded source SHA-256 prefixes, current
  ledger, checkout rules and retained checklist. WSL reported 1.6 GB free.
  The 32-wave fixture is running in fresh `soak-resume1`. A completed wave
  appends a `drained` row; only the final `verified` row establishes the
  all-wave peer counts and pagination check. Expected completion about 20:45.
- 19:12. Live fixed-seed buggy-mode probe (`buggy-resume1`) completed all
  three tickets in 2.91 s with two slots occupied, released all capacity
  and replayed the same results and attempts. The seed drew zero incidents
  at 25%; this pass measures concurrency, not recovery from an injected fault.
  Started a fresh zero-fault coding-console control, repeated release probes,
  and a complete pytest run. Their fresh evidence names are `coding-control1`,
  `edges-resume1.xml` and `full-resume1.xml`. The shell's default Node
  is 12.22.9; the Everything peer declares Node >=24, CI specifies 24.
  The broad rerun uses already-installed 22.17.1; check a supported runtime
  separately before qualifying the external peer.
- 19:17. Both exhausted-queue failures reproduced in `edges-resume1.xml`
  (2 failed, 3 passed). One undelivered reply still holds its resource.
  A linked unsent turn stays queued after cutoff. At 64 expired entries,
  a fresh input still gets HTTP 429 after restart. The ordinary queue
  drain and the two competing-window controls passed.
- `recovery-budget2.xml` passed three new probes. Killing a test-owned host
  after claim but before dispatch allowed both original jobs to finish once.
  Killing it after the peer received the request preserved its deadline and
  uncertain hold; the follower made no process. A mismatched restart in
  both cases could confirm the old receipt but returned 503 on new work.
  With a shared 5,200-token budget, three chats across a restart produced
  one physical call, 1,100 final tokens charged, two explicit budget
  rejections and zero final holds. The first harness run passed the budget
  probe but failed to serialize its child configuration before either crash
  probe started. The corrected harness passes the configuration as JSON.
- `coding-control1`, run ec354fac23ef, reproduced the two independent
  coding-check failures with synthetic fault rate zero. Both worker POSTs
  got HTTP 400 with the Haiku temperature deprecation. Separately, the
  pinned Everything fixture passed both stdio and HTTP on Node 24.11.1
  (`everything24.xml`); the old Node 12 failure was at peer startup.
- Offline Research trace: for PEP 618, 572 and 634 the successful MCP
  response bytes reappear by matching SHA-256 in the prepared extractor
  and reporter contexts (4f338a652bc0, 1959fc632955, 481c4fbec022;
  578, 770 and 665 bytes respectively). The PEP 618 extractor first
  claimed it had only a query. The PEP 634 reporter overstated the absence
  of evidence. The PEP 572 response distinguished the returned search
  summary from an independently fetched page. The private control had no
  external tool parts. Receipts show the visible request only. Retain the
  current ChatGPT routing as requested.
- 19:19–19:22. Seed 1 in `buggy-retry1` injected one unsent
  `unavailable` incident for PEARL-209. Its one fresh retry succeeded.
  Four simulation attempts, three actual submissions, three correct tags,
  peak two, no unresolved work, zero remaining occupancy, stable replay.
  `chain-tools1.xml`: all three probes passed. Two dependent follow-ups
  after a failed model turn failed explicitly with zero processes; the
  independent third follow-up finished. A stale prior-tail submission
  received 409 and a late steer became a single queued turn. A gated
  one-slot MCP read held only the tool resource. With three resident
  slots a private chat completed while two public researchers shared it;
  with one resident slot the private chat waited. Both configurations
  ended with two tool calls and no holds after duplicate input replay.
- `dense1`: 20 fixture waves in 40.81 s, 120 distinct exact answers, 160
  accepted submissions including 40 duplicates, 120 physical peer calls;
  local/cloud peaks 2/1, all holds released, pagination complete.
- `followups1` on `followups-host1` port 18768: two real Haiku desk
  chats started within 7 ms. Both cross-binding follow-ups were accepted
  before their respective head completed. The day desk used Steer and
  the night desk Queue.
  Both cloud replies contained only their correct codes, CYPRESS-468 and
  WILLOW-927, with the intended prior invocation pinned and no foreign
  process or ticket. Both repeat POSTs returned the same acknowledgement.
  All four completed in 17.04 s. This test-owned host exited normally.
  Reproduce with host flag `--workers 3` and client mode `followups` in
  new directories; raw prompts, receipts and transcripts are in the manifest
  and event log.
- 19:24. Offline rendering from the saved contexts reproduced all six
  adapter request digests against the original preparation receipts.
  Exact search text is present in all three Anthropic message payloads
  and all three native Codex input lists. Rendered extractor/reporter
  byte lengths were 1,224/2,951, 1,679/3,563 and 1,457/3,160 for
  PEPs 618, 572 and 634. No network calls in this inspection.
  Local settings control: UI 96000/32000, generic runtime 24000/4000;
  explicit 49152/16384 survives serialization, two reservations total
  131072, and a 12000/2000 replacement produces 14000 context.
  The settings table omits both `web_search_provider` and
  `chatgpt_search_enrollment`. The schema comparison found one difference:
  the design schema still requires at least one allowed change path.
- 19:25–19:30. Started `watchers1` with three independent clients reading
  the workspace index and OS dashboard on a 1.6 s cycle, 50 six-chat
  waves at eight-second intervals. Each reader writes its own timing log.
  `slow-mcp1.xml` finished in 184.69 s. An independent private report
  completed during a three-minute shared MCP read, then the queued lookup
  ran. A matched tool error freed its resident slot. The fixture POST
  503 still xfailed after recording a send and releasing both holds.
  `drift1.xml` reproduced all three contract, settings and preset failures
  when run by name. Both Everything tests passed separately on Node 24.
- Additional live operator case `readiness1`: two readiness paths against
  claude-haiku-5-5 and the same 96K/32K pair. The coding console's
  `/api/endpoint-test` failed after sending temperature 0.0. Its OS journal
  records HTTP 400, invalid_request_error and the exact deprecation.
  The CLI readiness helper returned `{"status":"ready"}`. Reproduce in
  fresh state with `tests/coding_sim_qualification.py DIRECTORY --readiness`.
  Also running a fresh two-assignment cloud-specialist comparison
  (`coding-cloud1`, run 8a639f65e2a9), and two more crash cuts after saving
  the model effect and after saving the graph answer. Local simulator and
  workspace configuration in the checkout were untouched.
- Second pause, 20:07. `crash-four1.xml` passed all four cuts in 15.26 s.
  Restoring after a saved effect or saved graph answer returned the right
  answer for each user, with exactly two physical requests for two chats
  and no lingering holds. The cloud-specialist control completed in
  approximately 165 s. It retained two accepted contributions in its
  disposable project. Both external helper checks exited zero. The
  default simulated-local trial remains failed. No test process survived
  the interruption. See the table at the top for the durable counts and
  the outstanding plan. The resume session's five qualification tools
  passed Ruff. No integration test was restarted as part of pausing.
- Handoff validation: project documentation generation and check passed
  for 466 files, 226 notes and 225 links after adding the FIX-0267 anchor.
  The graph and reading map passed for ten groups; Git whitespace checks
  passed. Existing long-guide advisories remain. Test ownership, investigation
  history and the runtime/provider backlog were updated. Setup, usage,
  runtime contracts and the Obsidian grouping needed no edits because the
  new behavior is confined to opt-in test scripts. The retained project
  checklist was read back in the repository's `AGENTS.md`.

## Third session, 20:16 Toronto

- User resumed testing. Rechecked the retained checklist in `AGENTS.md`,
  the dirty HEAD and all eight recorded source digests. The source pins
  match. WSL had 1.3 GiB free on disk and 17 GiB available RAM. All
  earlier evidence directories were present. The first two active testing
  periods totaled roughly 36 minutes before the interruption.
- Started fresh 32-wave endurance run `soak-resume2` at 20:16, expected
  last wave about 21:49. First drain passed. The full suite uses the
  installed Node 24.11.1 and Chromium in a separate process, producing
  `full-resume2.log` and, only on exit, `full-resume2.xml`. Some early
  endurance waves overlap the suite. Time the zero/three-reader trials
  separately after the full suite ends, logging any overlap with the
  low-frequency endurance fixture. No live provider runs were resumed.
- 20:18–20:21. Two new edge cases passed in `context-account1.xml`.
  A transport fixture gave a settled blank response with 11 reported
  tokens, then a successful retry with 11 more. Another chat on cloud
  answered while the first was held. After restart the sidebar attributed
  two completed requests to the local chat and one to cloud. Monitoring
  showed 22 and 11 tokens respectively. In a separate chat an 11,950-
  character Unicode reply exceeded the 12,000-character bound when joined
  to the follow-up prompt. The dependent turn failed before creating a
  process. Its independent successor received its own answer.
- Fresh live Research comparison `same-document1` / `same-document-host1`:
  an usher and a stage manager submitted **identical** prompts and private
  source IDs (`dispatch-note`) with different document text. Both were
  active together. Both cited the correct source. The usher received
  Willow Annex, CIRRUS-781; the stage manager received Cedar Studio,
  TOPAZ-492. Each had four succeeded effects (plan, private corpus lookup,
  extraction and report) and the shared journal had zero external MCP
  calls. The isolated host was closed. Inputs, answers and receipts are
  retained in the client directory.
- 20:22. Started a Chromium history test against a real fixture workspace:
  load 104 completed invocations, then submit four more from another
  client while the operator keeps the older page open. Compare the visible
  selector with the accepted IDs before and after a reload. Evidence in
  `history-browser1.xml`. For the upcoming monitor comparison, the test
  client now records separate index/OS times and skips overdue poll ticks
  like the UI. The earlier reader immediately repolled after a slow response.
- 20:22. Chromium reproduced a history gap. The operator loaded all
  104 invocations and selected an old one. After four more accepted
  submissions the new entries appeared and the selection persisted, but
  Reservations 004–007 disappeared from the selector. Older invocations
  was hidden. Reloading and reopening the older page showed all 108.
  The UI combines a moving latest-100 page with cached older pages
  without filling the gap between them. The XML and screenshot are in
  `history-browser1.xml` and `history-browser1/`. This is a visibility
  failure with durable data still present. The qualification HTTP client's
  read-only observation now fetches the named chat when its turn is off
  the first index page. A repeat includes that independent archive check.
- 20:24. Repeat `history-browser2.xml` lost the same four choices;
  reloading recovered them again, and the HTTP observer read the oldest
  receipt and answer without resending. Per-process inspection of all
  eight private Research effects found no other desk's code or room in
  the prompt parts or outputs. Runtime and test host closed with status 0.
  Endurance started with WSL PID 85849 (terminal 98382), full suite
  PID 94814 (terminal 17738). If a session is lost, check the command
  line and the latest journal timestamp before launching anything.
- 20:28. Full suite finished with **917 passed, 4 failed, 2 skipped and
  3 expected failures** (926 collected, 681.62 s). `full-resume2.xml`
  is the authoritative aggregate. The documented settings, design-schema
  and token-preset failures persisted. The fourth failure is
  `test_initial_check_discovery_pins_purposes_without_promoting_prerequisites`.
  Its setup selector passes a task dictionary without `assignment`;
  `AgentServices.process` indexes that field before registration and raises
  KeyError. No check-purpose assertion is reached. Six normal cloud/default
  setup cases and the separate discovered-check-purpose case passed.
  Production setup uses `make_task` with an assignment. This reproduces
  the minimal input incompatibility; ordinary setup failure was not observed.
  `setup-npm2.xml` independently reproduced the selector failure and
  passed the skipped npm housekeeping check using the installed Linux npm.
  Full-suite Everything and Chromium cases ran. The other skip is the
  public live ChatGPT CLI test (explicit opt-in). The three xfails remain
  the two implicit Simple provider choices and the POST 503 release case.
- 20:28. Started `watchers-control2`: 50 waves at eight-second intervals
  with zero extra readers and a CPU profile after timing. The broad suite
  had finished; the isolated npm/selector retest overlapped only the
  beginning. The low-rate endurance host continues independently.
- Read-only status command from the checkout:
  `.venv-mcp/bin/python tests/workspace_qualification_soak.py testing/qualification-20261124/soak-resume2 --report`.
  Substitute the control or reader directory as needed. The report uses
  completed JSONL lines, shows all send latencies and uses nearest-rank
  p95. A null verification field means the final end-to-end assertions
  have not been recorded. No host is opened and no submissions are made.
- 20:35. Zero-reader control finished in 394.44 s. All 50 waves drained:
  300 distinct answers, 400 matching HTTP acknowledgements, 300 physical
  sends, local/cloud peaks 2/1, no holds or unresolved effects. Send
  median/p95/max 0.026/1.034/1.072 s. Once-per-wave dashboard
  median/p95/max 0.037/0.080/0.093 s. The final CPU profile attributed
  0.106 s of 0.136 s to reading the journal snapshot. It contained
  6,318 current records (6,039,975 bytes of bodies), plus 8,117 events
  excluded by the dashboard query. The profile was taken after timing.
  Began the matched three-reader run `watchers2`, PID 215940. The
  endurance job was still running with 7/32 waves drained.
- 20:42. Three-reader trial `watchers2` finished in 397.91 s. Both
  matched trials verified 400 acknowledgements, 300 distinct calls,
  peer peaks 2 local / 1 cloud, and empty holds at every drain.
  With observers, send median/p95/max was 0.026/1.025/1.737 s and the
  once-per-wave dashboard was 0.044/1.856/2.365 s. Of 700 observer
  refreshes, 46 (6.6%) exceeded the 1.6 s UI interval. The readers
  skipped 16, 15 and 16 scheduled ticks and recorded zero errors.
  Their whole-refresh p95s were 1.762, 1.779 and 1.734 s. The chat
  index alone was at most 0.016 s at p95. Most delay was on the OS
  dashboard route. The post-timing CPU profiles attribute 0.052 of
  0.081 s (three readers) and 0.106 of 0.136 s (control) to reading
  the final snapshot. Those single profiles describe the work done and
  do not explain the entire concurrent HTTP tail. The previous WSL
  interruption has no established cause.
- 20:42. Both lane-wait cases passed in 2.41 s, `lane-wait1.xml`.
  One long local chat held the sole local endpoint slot. A second local
  chat waited. With two workspace workers the independent cloud chat
  stayed queued despite free cloud capacity. With three workers it sent
  before local release. Every invocation reached its own answer and peer
  exactly once. Treat this as a dispatch baseline for scheduler work.
  CLI search enrollment reported ready and idle. Began the explicit
  live CLI receipt check in fresh `cli-live-state2`.
- 20:43. The live CLI check passed in 40.80 s (`cli-live2.xml`).
  A Simple and a Research user each sent a distinct public PEP 618 query.
  Both ChatGPT MCP writes returned 200, found their own posted user turn
  in the conversation, and read back a nonempty assistant reply mentioning
  PEP 618. Each retained its own receipt, freed its account/pool holds and
  replayed its saved result without another external call. This check used
  scripted agent decisions. The earlier workspace runs exercised actual
  model extraction and reporting. Both skips from the broad suite have
  now passed in targeted runs with their prerequisites available. Read
  back the two normalized tool artifacts. Both supplied the official
  `peps.python.org/pep-0618/` URL. The Research reply identified
  `strict=False` and correctly described unequal-length inputs in both
  modes. The sampled artifact hash prefixes are `bb468799aa` and
  `84a7f2be0d`. A second lane-wait run passed both cases after a
  readability edit to the test. Ruff passed all five qualification scripts.

- 20:49. Two local-simulator desks shared two slots at one simulated
  token/s and zero injected faults, using a real loopback HTTP peer.
  The first desk had a saved, terminal provider reply but was still
  undergoing artificial delay. The peer received the second desk's
  request and withheld its reply. Killed only the disposable child
  simulator at this point, reopened the same journal and checked both
  calls. The OS marked both uncertain and retained both slots. The first
  desk's saved reply and 95-token usage remained readable; the other
  desk had no terminal receipt. Exactly two physical sends occurred.
  `sim-crash1.xml` and `sim-crash2.xml` agree. The latter also checked
  the identity and contents of the retained artifact. This qualifies
  conservative recovery. Returning the already-completed slot after a
  hard crash would require settlement using the durable simulator receipt.
  Do not infer free capacity from a disconnected driver.

- 20:51. Endurance has 12 of 32 waves drained, 72 completed effects
  and zero holds at the last drain. Documentation generation and check
  passed (466 files, 226 notes, 225 links). Graph check passed for ten
  groups, Ruff and Git whitespace checks passed. Existing long-guide
  advisories are informational. The endurance host is the only continuing
  qualification workload. Its next expected milestones are 16 waves at
  21:01, 24 at 21:25 and final verification around 21:49 Toronto.

- 21:02. Halfway readback of `soak-resume2` showed 16 drains, 128
  accepted POSTs, 96 peer entries and 96 exits, no nonempty drains.
  Send p95 was 1.019 s. Final answer and historical pagination assertions
  run at the end of the 32 waves.

- 21:14. Wave 20 drained at 21:13:32 with 120 completed effects,
  empty holds and no unresolved work. This passes the 100-entry first
  history page. The uninterrupted host and its original journal remain
  the source for the final pagination check.

- 21:26. At 24/32 waves the ledger had 192 accepted POSTs, 144 distinct
  peer calls and 144 peer exits. No drain had a hold or unresolved work.
  Send median/p95/max was 0.027/1.017/1.039 s. WSL had 1.2 GiB of disk
  space available on the checkout volume. The remaining eight waves
  continue on the same host and state.

- 21:38. An independent offline audit of the 28 drained waves matched
  all 168 original input IDs and exact prompt texts against the
  `turns` table in `workspace/workspace-v2.sqlite` opened read-only.
  Each persisted answer equaled its own input ticket, status was
  completed, and the completed-request count was one. All 224 HTTP
  acknowledgements matched the originally saved submission records.
  The completion ledger had 168 distinct invocation IDs in 168 rows.
  Repeat this audit after the final `verified` row.

- 21:49:33. The host wrote its final `verified` row and exited with
  status zero. Duration 5,582.37 s (93 min 2 s). All 32 waves drained.
  The 192 unique chats and 64 duplicate submissions produced 256
  accepted acknowledgements, 192 physical entries and 192 exits. All
  192 tickets matched their intended peers and answers. Observed peaks
  were two local and one cloud call. Every drain had empty holds and
  no unresolved work. All retained invocation IDs were reachable by
  pagination. Send median/p95/max was 0.026/1.017/1.039 s. The dashboard
  at drain measured 0.026/0.074/0.074 s. This endurance run used a
  loopback peer, on a shared machine with the overlaps recorded above.
- After host exit, repeated the read-only audit on the final workspace.
  The submitted and persisted ID sets matched exactly. All 192 prompt
  texts, exact answers, statuses and one-request counts matched, as did
  all 256 returned acknowledgements. The completion ledger had exactly
  192 rows for 192 distinct invocation IDs. Earlier interrupted runs
  were excluded from all these totals.
- Documentation review updated the test guide, investigation, owner
  backlog and fix history. Runtime, setup, usage and configuration
  guides retain the tested behavior. No production or configuration
  change was made. No note was added, moved or reclassified in this
  resumed session. Project rules were retained and read back in
  `AGENTS.md`. Raw evidence is machine-local and Git-ignored.

### What to test after an owning change

| First user action | Evidence needed for integration sign-off |
| --- | --- |
| Submit an independent chat after 64 queued followers expire behind an unresolved turn, then reopen the workspace. | New submission accepted, expired unsent turns terminal, original ambiguous operation still held, zero new physical sends for the expired inputs. Use the two expiry cases in `workspace_qualification_edges.py`. |
| Run the default coding console endpoint check and two concurrent local assignments in a fresh disposable project. | Readiness succeeds, both Haiku workers produce eligible changes and both independent checks pass with and without injected simulator faults. Compare against the retained cloud control. |
| Open public Research on a benign question with a verifiable answer, then compare its answer with the exact ChatGPT tool reply and both downstream model inputs. | The report accurately describes what search returned, preserves relevant source links and distinguishes a search answer from reading the primary document. Repeat the POST 503 fixture separately and verify the original uncertain write remains held. |
| Load all older invocations as an operator while a second user adds chats. | Each original and new choice remains reachable in the current tab, selection stays stable and the oldest receipt remains readable. Rerun the Chromium history case with a fresh state root. |
| Introduce scheduler admission or preemption on this host. | Compare the two-worker local-wait/cloud case to the retained three-worker control. Repeat interruption, shared-budget and receipt checks at the new source revision. Preserve original holds and charge only actual attempts. Run the matched dashboards to check refresh latency under equivalent load. |
| Resolve the four named broad-suite regressions. | Run each failing node ID and the complete suite at the same revision. Record opt-in live, transport and installed-browser prerequisites alongside the aggregate. |
