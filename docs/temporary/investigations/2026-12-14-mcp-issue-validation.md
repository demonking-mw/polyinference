# MCP issue validation and concurrent browser tests

14 December 2026 · Independent investigation

[PR #21](https://github.com/demonking-mw/polyinference/pull/21) · `feature/mcp` · `7890e66da74d92f058e08c6ce00d55050223802f` · 18 open and 2 closed issues. I read the issues, comments, #7 export and #20 PR note. All observations below use the PR head. No implementation changed.

**Priority.** Bound tools exposed project text to a public-only test peer (#27). Interrupted calls and failed cleanup can block unrelated chats. A rejected upload can leave an old quote ready to send. Live ChatGPT Search failed despite confirmed sign-in.

**Jump to the evidence** · [Setup](#reproduction-setup) · [Coding runs](#coding-console-and-status) · [Files and release reviews](#file-handling-and-interruptions) · [Concurrency and #23–28](#workspace-and-search-trials) · [ChatGPT and Exa](#concurrent-public-search-in-chromium) · [Read-only timeline](#optional-read-only-check-for-workspace-runs) · [Automated checks](#repeat-the-automated-checks)

### Issue verdicts

| Issue | Conclusion | Evidence |
| --- | --- | --- |
| [#1](https://github.com/demonking-mw/polyinference/issues/1) V1 testing and agents | Ongoing work, multiple agents built | Ran the coding console and general-agent workspace with Codex and Strata. See the live trials below. |
| [#2](https://github.com/demonking-mw/polyinference/issues/2) REA | Research request, integration unverified | Searched source, examples and V2 plans for `REA` and `reverse engineering`. Found research, no dedicated runner or V2 requirements list. |
| [#3](https://github.com/demonking-mw/polyinference/issues/3) Inference research | Partial research | Checked hardware and model notes including FIX-0108/0109 and ran Qwen on one laptop. No complete recommendation matrix for Macs, Spark, older PCs and high-end GPUs found. |
| [#4](https://github.com/demonking-mw/polyinference/issues/4) Frontend | Partly addressed | The coding UI exposes pause reasons. The failed quote in Chat directed me to seven successful steps. |
| [#5](https://github.com/demonking-mw/polyinference/issues/5) Paused without reason | Symptom not reproduced | Two paused calculator runs showed the blocker next to Paused and under Inspect issue. The original exact review message did not occur. |
| [#6](https://github.com/demonking-mw/polyinference/issues/6) Null report (closed) | Fix verified | Real paused setup returned JSON, exit 0, null report and `resolved=false`. |
| [#7](https://github.com/demonking-mw/polyinference/issues/7) Setup implements fix | Outcome reproduced, different sequence | Luna patched during setup turn 0. Assessment passed once, senior kept setup, plan 1 was empty. No development worker ran. |
| [#8](https://github.com/demonking-mw/polyinference/issues/8) Missing state (closed) | Fix verified | Both path typos exited 2. Neither created a folder or database. |
| [#9](https://github.com/demonking-mw/polyinference/issues/9) Scope warning | Missing feature confirmed | A project with zero matching write targets was accepted with HTTP 202 and no warning. |
| [#11](https://github.com/demonking-mw/polyinference/issues/11) Multiple processes | Built for general agents, partial overall | Three chats shared one OS. Agent Monitoring selects an invocation. The coding console still has a single active run. |
| [#12](https://github.com/demonking-mw/polyinference/issues/12) Observability | Partly built | Checked counts, waits and holds against SQLite. Cleanup links can name the wrong chat. No general critical-only log control found. |
| [#14](https://github.com/demonking-mw/polyinference/issues/14) MCP | Built with defects | Real Exa lookups and independent Echo over HTTP and stdio passed. Cleanup and recovery failed in several cases. |
| [#15](https://github.com/demonking-mw/polyinference/issues/15) Scheduler | Design present, user control unavailable | Reviewed the standalone scheduler proposal dated 8 November. Scheduling and Preempted were disabled in the workspace. See the two-worker trial. |
| [#20](https://github.com/demonking-mw/polyinference/issues/20) MCP qualification | Tested, live access defect | All six linked findings reproduced. Two settings rows are missing. Eight overlapping live searches failed before submission. |
| [#23](https://github.com/demonking-mw/polyinference/issues/23) Interrupted chat | Reproduced, timing dependent | One of two Luna trials left an unconfirmed operation, a queued chat and a rejected recovery command. |
| [#24](https://github.com/demonking-mw/polyinference/issues/24) Search account stuck | Reproduced in fixture | Malformed browser fixture JSON left the receipt prepared and the account unavailable after reconciliation. |
| [#25](https://github.com/demonking-mw/polyinference/issues/25) Malformed tool reply | Reproduced | Invalid content with a matching ID held one slot and blocked an unrelated local write. |
| [#26](https://github.com/demonking-mw/polyinference/issues/26) Rejected cancel | Reproduced through restart | HTTP 400 left a cancel hold after the read stopped. HTTP 202 cleared normally. |
| [#27](https://github.com/demonking-mw/polyinference/issues/27) File classification | Reproduced using synthetic data | Direct read was project. Bound read was public and a public-only in-memory peer received the marker. No external transmission. |
| [#28](https://github.com/demonking-mw/polyinference/issues/28) Long query | Reproduced with live Codex | Both attempts exited 2 for the same denied operation. No Exa request was sent. |

### Reproduction setup

Use disposable projects at the SHA above. On Linux Mint 22.3 I installed `python -m pip install -e '.[mcp,test]'` in Python 3.12.15, then Playwright 1.51.0 and Chromium 134. I used Codex subscription `gpt-6.1-sol` unless stated and omitted Haiku.

**Local provider.** Strata on an RTX 3080 Laptop GPU (16 GB) ran `qwen3.8-flash-next-coder-iq1_m`. I used Anthropic SSE at `http://127.0.0.1:8080/v1`, `/messages/count_tokens`, one local slot, high effort and 188416/16384 input/output limits. The saved Strata profile stayed unchanged.

**How to follow a workspace turn.** Start at the specific reply → **View processes**. Match the prompt and time in **Invocation**, choose **All** and **All bindings**, then sort by **Started**. Select a process and read **Recorded operations** below its reason. Compare that with **OS Monitoring → Resource holds**. A chat can fail while earlier steps all say Succeeded. Times and ID prefixes below identify my runs. Compare order and state changes on your machine.

| When you see… | Check next |
| --- | --- |
| Queued | Look for a start time or a process row. A blank start means the turn is still waiting for dispatch. HTTP 202 only confirms acceptance. |
| Paused | Expand the step. Record whether the call is still prepared, failed with a code, or has unconfirmed execution. The word Paused alone cannot distinguish them. |
| A finished reply but an unusable workspace | Check the resource list below the operation counts. Note the hold ID and the chat it opens before and after another submission. |

### Coding console and status

**#4, #5, #7, #9.** In a disposable Git project create `calc.py` with ordinary addition and subtraction and `divide(a,b)` returning `a // b`. Include a README, Python cache ignore file and `test_calc.py` with four unittest cases. Check 2+3=5, 4−1=3, divide(7,2)=3.5 and ValueError on division by zero. Before launch I saw two passes, one failure and one error.

Copy `examples/agent.mixed.json` to `.polyinference/test_project.json`. Use the local settings above, two workers, nine sprints, the project root, `python3 -m unittest`, allowed writes `["calc.py"]`, closure `["calc.py","test_calc.py"]`, cloud `gpt-6-luna` with a 600 s timeout. Run `polyinference ui --config .polyinference/test_project.json --port 8787`. In Chromium select the project, paste the following and click Start run.

> Fix divide(a, b) in calc.py so it returns true division (divide(7, 2) returns 3.5) and raises ValueError when b is 0. Preserve the public signatures of add, subtract and divide. Change only calc.py. Use one small worker task and run python3 -m unittest.

- **#7** Open **Agents → Task queue & history** and check which task made the change. In run `72254c6f811e`, all four tests passed, yet only `project_setup` appeared. Under **Inspect records** or in the saved run, look for `worker-setup-project`, the assessment and the first plan. Compare with `polyinference status .polyinference/ui/runs/<id>/state`. A setup process whose name starts with “worker” can make the task count misleading.
- **#5** Repeat with `.polyinference/agent.mixed.json`, Sol, fresh input, writes limited to `src/example.py`, closure including `pyproject.toml`, port 8785. Run `9cafacb501bd` paused. Inspect issue and the run bar both said no runnable tasks and requested new input or resolution. The private config was unavailable.
- **#9** Start on a folder containing `src/example.py` on port 8789. Enter the calculator path and press Tab. “Configured file scope · 4 files” remained visible, although the only allowed write target was absent. Start stayed enabled and returned 202. Both #5 and #9 then reverted setup, saved two empty plans and paused with the same blocker. The missing warning is visible before any model call.
- **#6** Use the built-in greeting fixture with `git_policy.mode=current` and cloud command `["/bin/false"]`. Start, wait for Paused and run status as above. In run `5f55bc336760`, look for `task/project_setup` still in progress, a null report and `resolved=false`. An empty task list misses the case. I got that earlier stop with the default Git policy.
- **#8** Run `polyinference status state_directory` in the clone and `polyinference status no_such_dir` in an empty folder. Check exit codes and list both directories. Both reported “State database not found” and left paths absent.

**#1 and #7 control.** In the coding UI use Sol, three sprints, current-branch Git policy and only `billing.py` writable. Leave `subtotal_cents` working and stub `discount_cents` to return zero. Ask for integer half-up rounding, ValueError outside 0–100%, unchanged subtotal, no setup edits and one local worker. Close the tab and reopen Agents. Compare these saved records in order.

| Checkpoint | Calculator, Luna | Billing, Sol and Qwen |
| --- | --- | --- |
| First patch | Setup issued `files.patch` in `model-0`, then ran checks. Reconciliation followed at turn 1. | Setup ran checks against the stub. Four of five tests failed. No setup patch. |
| Setup assessment | One assessment, `turn-3`, verdict `successful`. The issue export instead showed two assessments and a repair. | The text said “Setup is ready” and called the failures expected. The recorded verdict was `fail`. |
| Senior review and first plan | `resolution/report/setup-project` said `keep`. In `plan/1`, `task_spec_refs` was empty. | Setup was reverted. `plan/1` listed `task-spec/implement_discount`. |
| Who changed the code? | Only setup published. No development process followed. This reproduces the outcome through a different sequence. | `worker-1-implement_discount` patched at `tool-0`. The senior kept the change. Five tests passed. |

Billing run `b5ae886e48fb` took 9m16s. Check that 105 cents at 10% rounds to 11 and that −1% and 101% raise ValueError. I compared 101 percentages on ten amounts up to 10¹⁶+1 against Decimal half-up rounding. All 1,010 matched.

### File handling and interruptions

For the four-worker trials, copy `examples/general-agents.v1.json`, use the local endpoint above, bind general to local and set `max_workers=4`. Run `polyinference workspace examples/general-agents.v1.json --port 8781` and open two Chromium tabs.

**A failed replacement can reverse a budget decision.** In Simple attach UTF-8 `quote.csv` with `vendor,revision,amount` and `Home Office,v1,9200`. Replace it with Windows-1252 `quote.csv` containing `Büro,v2,12000`. Look for “The encoded data was not valid.” The same filename chip stayed visible and Send stayed enabled. Select Cloud and ask for the latest revision and budget impact.

In the browser's Network panel, inspect the test request to `/api/workspace/send`. The decisive field was `documents["quote.csv"]` containing `Home Office,v1,9200`. The first chat failed without a price. **View processes** showed four successful answer decisions interleaved with three successful document lookups. No failed step explained the error.

Repeat during concurrent searches in separate workspaces. Ask “Please write a line for the event budget using quote.csv. Include vendor, revision, quoted cost, and amount above or below a 10,000 cap. Do not ask me to send the file again.” The rejected replacement yielded **v1, 9,200, 800 below**. Uploading UTF-8 v2 alone yielded **v2, 12,000, 2,000 above**. The browser test confirms v1 in the outgoing request.

- **Steering versus context.** Ask Simple for a Wednesday release-delay email citing QA and three next steps. During generation click Steer with “Change the release day to Thursday. Keep the email under 70 words.” It queued with `steer_unsupported`. The first reply listed next steps. The second asked people to update schedules but lost QA and all three steps. Both appeared in the same chat. The second turn had `included_run=null`. Compare the queued release update below with Include previous exchange enabled.
- **Mixed agents.** While that ran, start three chats in under a second. Research read `handoff.txt` and correctly reported a 21-day headphones return period, waived fee and missing exact date, with a file citation. Writer's two-sentence notice preserved Tuesday 09:00–09:20 UTC, read-only access and 09:30 update. Supervisor gave a preflight integrity check, rollback trigger and post-check for a SQLite rehearsal on a copy. Check both monitors while switching chats. I saw two cloud waiters behind one busy cloud slot.
- **Interrupted dispatch plan.** In fresh state use low local effort. Attach `routes.csv` with three loads, `shift changes.txt` with a storm and a flat tire, and `drivers.md` with capacities. Ask Research for corrected departures and assignments. Queue `yard.txt` delaying Lee to 09:30 with previous exchange enabled. Interrupt during **Local extraction 1**. Plan and Evidence lookup 1 had succeeded. After restart the cloud reservation was released, but `extract-0` was uncertain with a retained local reservation of 16,720 tokens. Filenames survived. Ask Cloud Simple in a new chat for the meeting time and room in `schedule.txt` (15:45, Room 27). Both it and the correction stayed queued for 21s with no start time. The new chat had no dependency on the dispatch plan.
- **Invoice comparison.** Attach `order.txt` (PO-684, 180 seats), then separately attach `invoice.csv` (INV-671, 192 seats). Only the second chip remained. Select both together, switch to OS and back and check for two chips. Public search was hidden. In Playwright intercept `**/api/workspace/send`, call `route.fetch()`, note the 202 response ID, then `route.abort()` to simulate losing the acknowledgement. Remove the intercept, reload and click **Confirm send**. The request went to `/api/workspace/confirm` and returned the original ID. Only one turn existed, with the correct 12-seat credit and both IDs.

**Two simultaneous release reviews.** In two Research tabs attach four identically named files per project, changing the data as follows. In `launch.md` cancel a draft Friday 09:00 launch and amend the window. In `gate.csv` require 120 passed orders, rollback under ten minutes and zero P1s. In `handoff – final.txt` require all gates and a signature, with none yet filed. End `tickets.txt` with the ticket and log room after 120 staging rows. All times are UTC.

| Project | Friday window | Approver, Thursday cutoff | Orders / minutes / P1s | Ticket and room | Verified decision |
| --- | --- | --- | --- | --- | --- |
| Orchard | 16:30 | Sam, 15:00 | 120 / 14 / 1 | OPS-735, Redwood | Hold, two failed gates (12m40s) |
| Harbour | 12:45 | Taylor, 11:00 | 120 / 6 / 0 | OPS-163, Birch | Eligible to seek approval, still unsigned (16m) |

1. Ask for the amended window and approver, a gate table and approval status, ticket and room. Request filenames, contradictions and two actions.
2. While Orchard runs, enable Include previous exchange and Queue `late-update.txt` with a Thursday 14:15 retest at seven minutes, P1 closed, Sam still unsigned. Ask what changed, who acts by when and for a two-sentence room update. Submit Harbour, close that tab, visit OS and reload.
3. In **View processes** look for Plan, three alternating Evidence lookup and Local extraction pairs, then Report. While Orchard ran, Harbour had started in the other tab. Orchard’s update stayed queued for 12m34s and started 1.26s after its parent finished. It took another 6m55s. Reopen both chats after restart. All three answers survived without extra calls.

**Check the reasoning against the files.** The final reports mentioned conflicting source counts. In both runs the saved inputs to extractions 1 and 3 contained the handoff, launch note and tickets. Extraction 2 received the handoff, launch note and `gate.csv`. Each step saw three sources, and the report used all four. A “missing fourth file” comment in one step therefore did not establish an upload failure.

**Check the amendment separately.** Each new lookup returned only `late-update.txt`. The turn’s `included_run` pointed to Orchard. The reply changed rollback from 14 to 7 and P1s from 1 to 0, preserved 120 orders, and still required Sam by Thursday 15:00. It kept Friday 16:30 and Redwood. Taylor, 12:45 or Birch would indicate cross-chat mixing. At 1440×920 and 390×844, View processes remained reachable but the tables showed raw Markdown.

### Workspace and search trials

**#1, #4, #11, #12, #15.** In the four-worker workspace, use Simple and submit without waiting.

1. Ask Qwen for six checks for a Python CLI SQLite migration, including dry run, backup and rollback, under 140 words. Enable Include previous exchange and Queue a rewrite as three go/no-go criteria retaining rollback.
2. Click New chat and ask Qwen for a two-line correction to `divide(a,b): return a // b`, raising ValueError on zero, with two unittest assertions. In the second tab select Cloud and ask for a two-sentence migration delay notice mentioning 17 December and no downtime.
3. Open Agent Monitoring, inspect the invocation list, then OS Monitoring. Refresh Chat and check all replies. Repeat with a fresh root, two workers and port 8782. Compare `created_at` and `started_at` in the workspace SQLite turns with the observed slot counts.

| Workers | Cloud wait before start | Outcome |
| --- | ---: | --- |
| 4 | 0.096 s | One local waiter, both slots busy. The cloud notice took 6.36s once started and finished 35s before the first local answer. |
| 2 (default) | 48.963 s | Cloud stayed idle. When the checklist finished, its queued rewrite started 0.155s later. The notice started 0.096s after the divide chat finished and needed only 5.49s to answer. |

**How to distinguish waiting from slow generation.** Measure `started_at − created_at` on the cloud turn separately from `finished_at − started_at`. With two workers, local work occupied both workers while only one could use the local model. The independent cloud request waited despite a free cloud slot. All eight turns completed in the right chat. The rewrite retained rollback. The notice kept 17 December and no downtime. Reloading during polling sometimes logged `BrokenPipeError` without losing a turn.

**Isolation.** In two fresh chats attach different files both named `handoff.txt`. Ask “Check handoff.txt and reply with just the order number, weekday, city and transport.” Send 0.32 s apart. Answers matched BRAVO-134 / Friday / Hamilton / rail and DELTA-592 / Tuesday / Ottawa / van. Neither included the other order.

**#23.** Use the original general example with cloud model `gpt-6-luna` on port 8799. Ask Simple “explain what a hash function is”. Send terminal Ctrl+C during the active request. Relaunch with the same config, refresh, click New chat and send “what is 2+2”. Check OS Monitoring.

- **Clean shutdown.** Interrupting about 0.7s after observing active work gave a clean exit in 4.32s. The original answer survived, its `decide-0` had `confirmed_stopped`, and the cloud reservation was released. The second turn started in 0.147s and answered 4.
- **Blocked restart.** In fresh state, interrupting about 0.05s after active took 5.28s to exit. Chat showed **Needs reconciliation** on the first message and **Queued** on the second. The only recorded effect was the first `decide-0`, now uncertain. A cloud reservation for 1,375 tokens remained held. The second chat had no start time or model call during 19s of observation. The exit duration alone is a poor indicator.
- **Recovery check.** Copy the operation ID from OS Monitoring. I ran `polyinference reconcile <state>/shared-v2/effective-config.json <operation-id> --confirm-stopped --evidence /dev/stdin` with a test note. It exited 2 at config validation, requiring `objective` and nonempty `allowed_write_paths`, before consuming evidence. The hold remained. I did not test main.

**#14, #20, #24–27.** Save each linked #24–27 Python block outside the clone and run `python /path/to/repro_N.py` from the clone root. Check printed results even on exit 0. In #27 replace the physical line break in the fixture string with `\n`.

| Case | Control and observed difference |
| --- | --- |
| #24 | With `browser_unavailable`, the receipt was `terminal` and `account_available=True`. Broken fixture JSON produced “Process has unsettled effects”, `uncertain/result_unverified` and a `prepared` receipt. The last line still showed `settled=False account_available=False`. This distinguishes the stuck account from an ordinary sign-in failure. |
| #25 | Both replies matched the read ID. The image gave `failed/confirmed_stopped/result_unverified`, zero holds and a successful `artifacts.put`. The widget gave `uncertain/unknown/reply_unresolved`, one hold and `artifacts.put=denied/reconciliation_required`. Reconciliation reported no installed evidence verifier. |
| #26 | Cancel A’s delayed read with capacity two, then release its reply. A printed `cancelled confirmed_stopped none`. Check the separate control rows. Discovery settled but cancel stayed uncertain after HTTP 400. B got `denied reconciliation_required` despite spare capacity. Reopen and request resume to see `notifications/cancelled`. With HTTP 202 the hold cleared and B succeeded. |
| #27 | The same synthetic file gave `['project']` for the kernel read and `public` for the bound read. Check the last two fields together. Send succeeded and the in-memory peer’s `message` contained the file’s marker including the final newline. A label change alone would not demonstrate delivery. |

**#28.** Run the [issue command](https://github.com/demonking-mw/polyinference/issues/28) twice on the same fresh example state with Sol. The 694-character task produced a 734-character lookup. Both runs exited 2 with `denied (capability_denied)` on `8b497461…`. Compare the sequence in each journal.

| Input | Evidence to look for |
| --- | --- |
| Oversized, then identical retry | One successful `decide-0` across both attempts. `lookup-0` was denied with `not_started`, no send time and no wire ID. No second model decision corrected it. |
| Short query, fresh state, explicit Exa | “Use web search for the official Python PEP that added zip(strict=True). Give the PEP and its URL.” produced `decide-0 → lookup-0 → decide-1`, wire ID 3, and PEP 618. |
| Offline boundary control | Hold the task and provider fixed. Return a generated lookup of 500 characters, then 501 in fresh state. Only 500 reached the peer. The relevant length is the generated lookup. |

### Concurrent public search in Chromium

For each provider use a fresh copy of the workspace example. Set `web_search_provider` explicitly, `max_workers=8`, general to cloud and `cloud.max_inflight=3`. Open two tabs. Alternate tabs, clicking New chat → Simple → More → Allow public web search. Send each question without waiting. Open OS Monitoring, then each chat → View processes → Document lookup 1. The monitor calls this step **Local** even for external searches. Read the operation details for failures.

**Live ChatGPT Search, port 8793.** Install the browser extra. With Chrome absent from PATH I used Google's Chrome 159 package in the supported private fallback directory. Run `polyinference search setup examples/general-agents.v1.json`, sign in, choose Exit and run `search status` on the same config. It reported ready and unoccupied. Ask for one web search, PEP number, Python version and official link for strict zip. After failure, the user checked that the same profile still showed a signed-in account and exited again.

- Repeat strict zip and add dataclasses, pathlib, type hints, f-strings, dictionary union, assignment expressions and tomllib. Eight accepted in 10.0s with eight distinct write keys. Six were waiting in the MCP queue at one point.
- **Trace one failed turn.** The header showed ChatGPT Search, followed by “The agent could not finish.” Answer decision 1 succeeded. Document lookup 1 showed **Paused → OS recorded a pause**. Expand it to see **capability call · failed → Failure · no_access_token**. No Answer decision 2 followed. The first lookup and all eight concurrent attempts had `not_started` at the provider, with no account hold after draining. Status still said ready. The browser peer received the tool request but did not submit a conversation.
- Run `POLYINFERENCE_MCP_LIVE_CHATGPT=1 python -m pytest 'tests/test_general_agents.py::test_cli_chatgpt_search_receipts[live]'`. Simple and Research both failed the same way. This tests failure handling. A successful live conversation and its read-back remain unverified. I did not inspect credentials.

**Synthetic ChatGPT Search, port 8792.** Set `chatgpt_search_enrollment` to the directory of the successful fixture from the CLI test. Use this 16 October schedule in `assistant_tail_text` for both synthetic trials. Workshops start 45 minutes apart and doors open ten minutes before each start.

| Workshop / room | Start | Doors | Workshop / room | Start | Doors |
| --- | --- | --- | --- | --- | --- |
| Atlas / Cedar | 09:30 | 09:20 | Grove / Oak | 14:00 | 13:50 |
| Brook / Pine | 10:15 | 10:05 | Hill / Rose | 14:45 | 14:35 |
| Cove / Elm | 11:00 | 10:50 | Isle / Fir | 15:30 | 15:20 |
| Delta / Spruce | 11:45 | 11:35 | Jet / Moss | 16:15 | 16:05 |
| Echo / Ash | 12:30 | 12:20 | Kite / Maple | 17:00 | 16:50 |
| Field / Birch | 13:15 | 13:05 | Lake / Willow | 17:45 | 17:35 |

Ask for the date, room, start and door time of one workshop per chat. All 12 were correct in 4m11s after a 15.4s burst. Brook reached the tool before Atlas, although I submitted Atlas first. Match answers by workshop even if replies arrive out of order. After restart there were 12 matching query hashes and receipt IDs, no repeats and no holds. The identical source text cannot reveal swapped provider replies.

**Counting calls.** Each successful Simple chat showed five completed requests. There were two model decisions, MCP `initialize` and `tools/list`, and one search. The 12 chats produced 12 actual search calls. Count the per-invocation `mcp/call` entries when checking for duplication.

**Two projects sharing that synthetic account.** Start fresh servers on 8795 and 8796 using the same fixture directory. Alternate eight Simple searches in 2.35 s. For each ask for the room, date, start and door times, plus one calculation. Submit the separate budget questions above before answers arrive. Each OS showed three occupied cloud slots and two waiters.

- Ask the setup team for arrival 25 minutes before doors. Atlas, Delta, Lake and Kite correctly gave 08:55, 11:10, 17:10 and 16:25. Atlas called the room “Atlas” instead of Cedar. My wording “set up the Atlas room” could have led the model.
- Ask for shuttle departure 35 minutes before doors. Jet, Echo and Cove correctly gave 15:30, 11:45 and 10:15. Jet showed six completed requests. A model retry after `NativeJobStopped` accounted for the extra request. There was only one Jet search receipt.
- **Grove stalled before send.** I expected Oak and 13:15. The chat said **Needs reconciliation**. In View processes, Document lookup 1 was paused and its recorded call was **prepared**. OS showed **Idle**, zero unconfirmed and no holds. The server logged `OperationalError`. The MCP call was still queued with no wire ID or receipt after restart. The other seven searches had terminal receipts. Unlike #24, no account owner remained.
- **Controlled comparison.** Run `test_search_account_contention_before_send` in `tests/test_ui_workspace_browser.py`. With a two-second write transaction on a disposable fixture ledger during Send, the same unsent call, reconciliation message and Idle status appeared. Without the lock, the simulated browser failure settled cleanly. The original error's cause remains unconfirmed.

**Live Exa, port 8794.** Send the first six Python questions above in 6.1 s. All six answers and URLs matched the official entries for [618](https://peps.python.org/pep-0618/), [557](https://peps.python.org/pep-0557/), [428](https://peps.python.org/pep-0428/), [484](https://peps.python.org/pep-0484/), [498](https://peps.python.org/pep-0498/) and [584](https://peps.python.org/pep-0584/), including target versions.

**Exa cleanup and the wrong chat link.** Capture the hold before submitting more work.

1. When all six answers appear, check **OS Monitoring**. Mine showed 18 succeeded, 0 unconfirmed and **Awaiting reconciliation**. Under Resource holds, `Retained · MCP · exa-public · cleanup` identified the dictionary chat (`316cdf71`) and control ending in `0008`.
2. Send “Draft a one-line reminder to sign the invoice before noon. No lookup is necessary.” without search. Then send the assignment expressions question with search. Both returned 202 but stayed queued through restart. Neither had a start time or a process row.
3. Inspect the same cleanup button. Its control number stayed fixed but its chat ID changed to the assignment question (`ec4ccfff`). The saved HTTP session still belonged to the dictionary chat. In the scripted DELETE 503 test, clicking the link opened the new reminder that had never searched. The live cause of the cleanup failure is unknown.

### Additional findings

- **Search defaults.** Repeat the short query without `--web-search-provider exa` on an unenrolled machine. Simple selected ChatGPT Search and exited 1 with an uncaught `FileNotFoundError` for the enrollment directory. Existing expected failures cover implicit and auto selection. A separate synthetic POST 503 test recorded a sent request as never started and released the account. No live 503 was attempted.
- **History gap.** In Agent Monitoring after 101 numbered chats, load **Older invocations**. Verify orders 1, 2 and 101 are selectable. Submit order 102 from another client. The menu still had 101 entries. It gained 102 and lost 2, while 1 remained and the older button stayed hidden. The chat API still returned order 2. This isolates the gap to the selector.
- **Settings reference.** The [#20 PR observation](https://github.com/demonking-mw/polyinference/pull/21#issuecomment-7501752905) reproduced. Run `python -m pytest tests/test_context_safety.py::test_os_settings_reference_covers_every_exported_field`. It stops at missing `RuntimeConfig.web_search_provider`. Comparing every field in the seven tested models with `design-docs/simplified-os/AGENT_SETTINGS.md` also found `chatgpt_search_enrollment` missing. The schema generator check passed.

### Optional read-only check for workspace runs

Run from the directory containing the example workspace’s `.polyinference` folder. The times are UTC. Match the eight-character prefix to the hold or invocation. A dash means the field was empty. For the interrupted dispatch trial, both queued turns had blank start times. Only the driver correction had a prior turn. For Grove, the turn had a start time but the MCP row showed `queued None`.

<details>
<summary>Show turn timing and MCP state without printing prompt or document contents</summary>

```bash
python - <<'PY'
import json, sqlite3
from pathlib import Path
root = Path(".polyinference/general-agent-run")
def rows(file, sql):
    with sqlite3.connect((root / file).resolve().as_uri() + "?mode=ro", uri=True) as db:
        return [json.loads(raw) for raw, in db.execute(sql)]

print("Turn     Status          Created      Started      Finished     Prior turn")
for t in sorted(rows("workspace-v2.sqlite", "SELECT body FROM turns"), key=lambda t: t["sequence"]):
    times = [(t.get(k) or "")[11:23] or "-" for k in ("created_at", "started_at", "finished_at")]
    print(t["id"][:8], t["status"].ljust(15), *(s.ljust(12) for s in times), (t.get("included_run") or "-")[:8])

print("Turn     MCP state and wire ID")
for c in rows("shared-v2/state/records.sqlite", "SELECT body FROM records WHERE key LIKE 'mcp/call/%'"):
    print(c["invocation"][:8], c["state"], c.get("wire_id"))
PY
```

</details>

### Repeat the automated checks

**190 passed, 9 expected failures, 1 skipped** in the final 200-case selection with temporary storage under `/dev/shm`. Six added cases reproduced #26, #28, stale quotes, history loss, cleanup misattribution and account contention. Three existing expected failures cover provider selection and POST 503. The skipped live test failed separately, as did the settings reference check.

An earlier on-disk run timed out during concurrent model work. With Strata stopped, the on-disk rerun passed 189, skipped one and reproduced eight expected failures before the two contention cases were added. I ran the pair separately on disk. The control passed and the busy case reproduced. Coverage is limited to the selected tests and workflows.

Use the QA branch for the added cases. Install Chromium with `python -m playwright install chromium`. With Node 24 install the locked Everything fixture and run this selection in Bash.

```bash
npm ci --prefix tests/fixtures/mcp-everything --ignore-scripts
WORKSPACE_BROWSER_REQUIRED=1 POLYINFERENCE_MCP_FIXTURE_REQUIRED=1 \
  python -m pytest -p no:cacheprovider -q -rsx --tb=line --maxfail=5 \
  tests/test_{ui_workspace_browser,ui_workspace,ui_os,ui_agents,ui_frontend,ui}.py \
  tests/test_{general_agents,builtin_web_search,mcp_transport,mcp_everything,mcp_base_install}.py \
  tests/test_{cli,cli_status,progress,runtime_general}.py
```
