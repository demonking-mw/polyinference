# MCP issue validation and concurrent browser tests

14 December 2026 · Independent investigation

[PR #21](https://github.com/demonking-mw/polyinference/pull/21) · `feature/mcp` · `7890e66da74d92f058e08c6ce00d55050223802f` · 18 open and 2 closed issues. I read the issues, comments, #7 export and #20 PR note. All observations below use the PR head. No implementation changed.

**Priority.** Bound tools exposed project text to a public-only test peer (#27). Interrupted calls and failed cleanup can block unrelated chats. A rejected upload can leave an old quote ready to send. Live ChatGPT Search failed despite confirmed sign-in.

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

### Coding console and status

**#4, #5, #7, #9.** In a disposable Git project create `calc.py` with ordinary addition and subtraction and `divide(a,b)` returning `a // b`. Include a README, Python cache ignore file and `test_calc.py` with four unittest cases. Check 2+3=5, 4−1=3, divide(7,2)=3.5 and ValueError on division by zero. Before launch I saw two passes, one failure and one error.

Copy `examples/agent.mixed.json` to `.polyinference/test_project.json`. Use the local settings above, two workers, nine sprints, the project root, `python3 -m unittest`, allowed writes `["calc.py"]`, closure `["calc.py","test_calc.py"]`, cloud `gpt-6-luna` with a 600 s timeout. Run `polyinference ui --config .polyinference/test_project.json --port 8787`. In Chromium select the project, paste the following and click Start run.

> Fix divide(a, b) in calc.py so it returns true division (divide(7, 2) returns 3.5) and raises ValueError when b is 0. Preserve the public signatures of add, subtract and divide. Change only calc.py. Use one small worker task and run python3 -m unittest.

- **#7** Check setup, effects, plan and `polyinference status .polyinference/ui/runs/<id>/state`. Run `72254c6f811e` recorded `files.patch` at model-0, reconciliation at turn 1 and assessment at turn 3. Only setup published. Four tests passed on rerun. The issue export showed two assessments. My patch preceded any assessment.
- **#5** Repeat with `.polyinference/agent.mixed.json`, Sol, fresh input, writes limited to `src/example.py`, closure including `pyproject.toml`, port 8785. Run `9cafacb501bd` paused. Inspect issue and the run bar both said no runnable tasks and requested new input or resolution. The private config was unavailable.
- **#9** Start on a folder containing `src/example.py` on port 8789. Enter the calculator path, press Tab and inspect scope. “Configured file scope · 4 files” appeared. Start remained enabled. Run `747ca65af963` paused later with the same blocker.
- **#6** Use the built-in greeting fixture with `git_policy.mode=current` and cloud command `["/bin/false"]`. Start, wait for Paused and run status as above. Run `5f55bc336760` retained `task/project_setup` without a report. With default Git policy the fault occurred before task creation.
- **#8** Run `polyinference status state_directory` in the clone and `polyinference status no_such_dir` in an empty folder. Check exit codes and list both directories. Both reported “State database not found” and left paths absent.

**#1 and #7 control.** In the coding UI use Sol, three sprints, current-branch Git policy and only `billing.py` writable. Leave `subtotal_cents` working and stub `discount_cents` to return zero. Ask for integer half-up rounding, ValueError outside 0–100%, unchanged subtotal, no setup edits and one local worker. Close the tab, reopen Agents. Setup failed grading despite a positive readiness assessment. Senior reverted it and accepted the local worker’s single-file change. Run `b5ae886e48fb` took 9m16s. Five tests passed, up from one. I checked 101 percentages on ten amounts up to 10¹⁶+1 against Decimal half-up rounding. All 1,010 matched.

### File handling and interruptions

For the four-worker trials, copy `examples/general-agents.v1.json`, use the local endpoint above, bind general to local and set `max_workers=4`. Run `polyinference workspace examples/general-agents.v1.json --port 8781` and open two Chromium tabs.

**A failed replacement can reverse a budget decision.** In Simple attach UTF-8 `quote.csv` with `vendor,revision,amount` and `Home Office,v1,9200`. Replace it with Windows-1252 `quote.csv` containing `Büro,v2,12000`. The decoder showed an error but left the filename and Send enabled. Select Cloud and ask for the latest revision and budget impact. The server received v1. The first chat failed without a price and referred me to seven successful steps.

Repeat during concurrent searches in separate workspaces. Ask “Please write a line for the event budget using quote.csv. Include vendor, revision, quoted cost, and amount above or below a 10,000 cap. Do not ask me to send the file again.” The rejected replacement yielded **v1, 9,200, 800 below**. Uploading UTF-8 v2 alone yielded **v2, 12,000, 2,000 above**. The browser test confirms v1 in the outgoing request.

- **Steering versus context.** Ask Simple for a Wednesday release-delay email with three next steps. During generation click Steer with “Change the release day to Thursday. Keep the email under 70 words.” It queued with `steer_unsupported`. The second message mentioned Thursday but lost the QA explanation and three next steps. The recorded follow-up input contained no previous exchange. Leave Include previous exchange on for related requests.
- **Mixed agents.** While that ran, start three chats in under a second. Research read `handoff.txt` and correctly reported a 21-day headphones return period, waived fee and missing exact date, with a file citation. Writer's two-sentence notice preserved Tuesday 09:00–09:20 UTC, read-only access and 09:30 update. Supervisor gave a preflight integrity check, rollback trigger and post-check for a SQLite rehearsal on a copy. Check both monitors while switching chats. I saw two cloud waiters behind one busy cloud slot.
- **Interrupted dispatch plan.** In fresh state use low local effort. Attach `routes.csv` with three loads, `shift changes.txt` with a storm and a flat tire, and `drivers.md` with capacities. Ask Research for corrected departures and assignments. Queue `yard.txt` delaying Lee to 09:30 with previous exchange enabled. Press Ctrl+C during Local extraction 1. Restart and ask Cloud Simple for a meeting time and room from `schedule.txt` in a new chat. Filenames survived. Local needed reconciliation. Both pending turns remained queued for 21s.
- **Invoice comparison.** Attach `order.txt` (PO-684, 180 seats), then separately attach `invoice.csv` (INV-671, 192 seats). The second selection replaced the first without warning. Selecting both together survived switching to OS and back. Invalid UTF-8 and duplicate-name selections were rejected while the previous selection remained sendable. Public search was hidden. I dropped the HTTP 202 response in Chromium after the server accepted the comparison, reloaded, then clicked Confirm send. It recovered the same ID, and the single reply correctly credited 12 seats with both IDs.

**Two simultaneous release reviews.** In two Research tabs attach four identically named files per project, changing the data as follows. In `launch.md` cancel a draft Friday 09:00 launch and amend the window. In `gate.csv` require 120 passed orders, rollback under ten minutes and zero P1s. In `handoff – final.txt` require all gates and a signature, with none yet filed. End `tickets.txt` with the ticket and log room after 120 staging rows. All times are UTC.

| Project | Friday window | Approver, Thursday cutoff | Orders / minutes / P1s | Ticket and room | Verified decision |
| --- | --- | --- | --- | --- | --- |
| Orchard | 16:30 | Sam, 15:00 | 120 / 14 / 1 | OPS-735, Redwood | Hold, two failed gates (12m40s) |
| Harbour | 12:45 | Taylor, 11:00 | 120 / 6 / 0 | OPS-163, Birch | Eligible to seek approval, still unsigned (16m) |

1. Ask for the amended window and approver, a gate table and approval status, ticket and room. Request filenames, contradictions and two actions.
2. While Orchard runs, enable Include previous exchange and Queue `late-update.txt` with a Thursday 14:15 retest at seven minutes, P1 closed, Sam still unsigned. Ask what changed, who acts by when and for a two-sentence room update. Submit Harbour, close that tab, visit OS and reload.
3. Reopen both chats after restart. Both reports corrected intermediate claims of a missing fourth source. The update waited 12m34s, then took 6m55s. It carried forward the right project, changed exactly two gates and still required Sam by 15:00. All three answers survived with no extra calls. At 1440×920 and 390×844, View processes remained reachable but the gate tables showed raw Markdown.

### Workspace and search trials

**#1, #4, #11, #12, #15.** In the four-worker workspace, use Simple and submit without waiting.

1. Ask Qwen for six checks for a Python CLI SQLite migration, including dry run, backup and rollback, under 140 words. Enable Include previous exchange and Queue a rewrite as three go/no-go criteria retaining rollback.
2. Click New chat and ask Qwen for a two-line correction to `divide(a,b): return a // b`, raising ValueError on zero, with two unittest assertions. In the second tab select Cloud and ask for a two-sentence migration delay notice mentioning 17 December and no downtime.
3. Open Agent Monitoring, inspect the invocation list, then OS Monitoring. Refresh Chat and check all replies. Repeat with a fresh root, two workers and port 8782. Compare `created_at` and `started_at` in the workspace SQLite turns with the observed slot counts.

| Workers | Cloud wait before start | Outcome |
| --- | ---: | --- |
| 4 | 0.096 s | Both slots busy, one local waiter. Cloud answered before the first local reply. |
| 2 (default) | 48.963 s | Local work occupied both workers including one waiting for a slot. Cloud stayed idle until the second local chat finished. |

All eight turns completed in the right chat. Follow-ups waited for their parent. One journal served each workspace. Start run was disabled during active coding work. Reloading during polling sometimes logged `BrokenPipeError` without losing a turn.

**Isolation.** In two fresh chats attach different files both named `handoff.txt`. Ask “Check handoff.txt and reply with just the order number, weekday, city and transport.” Send 0.32 s apart. Answers matched BRAVO-134 / Friday / Hamilton / rail and DELTA-592 / Tuesday / Ottawa / van. Neither included the other order.

**#23.** Use the original general example with cloud model `gpt-6-luna` on port 8799. Ask Simple “explain what a hash function is”. Send terminal Ctrl+C during the active request. Relaunch with the same config, refresh, click New chat and send “what is 2+2”. Check OS Monitoring.

- Interrupting about 0.7 s after observing active work gave a clean exit in 4.32 s. The second answer was 4.
- In fresh state, interrupting about 0.05 s after active took 5.28 s to exit. One retained cloud hold survived restart. The second chat remained queued for the 19 s observation window. I ran `polyinference reconcile <state>/shared-v2/effective-config.json <operation-id> --confirm-stopped --evidence /dev/stdin` with a test note. It exited 2 on missing objective and empty allowed paths before consuming evidence. I did not clear the hold or test main.

**#14, #20, #24–27.** Save each linked #24–27 Python block outside the clone and run `python /path/to/repro_N.py` from the clone root. Check printed results even on exit 0. In #27 replace the physical line break in the fixture string with `\n`.

| Case | Control and observed difference |
| --- | --- |
| #24 | Simulated browser unavailable settled and freed the account. Broken fixture JSON produced `uncertain/result_unverified`, ledger `prepared`, reconcile false. No live Chrome failure was induced. |
| #25 | Stdio image reply failed cleanly. Widget reply gave `reply_unresolved` and `artifacts.put` was denied. Reconcile found no verifier. |
| #26 | Cancel the delayed read with HTTP capacity two, release the reply, then call from B. A was confirmed stopped. B received `reconciliation_required`. Reopening and requesting resume still reported `notifications/cancelled`. Compare HTTP 202 in the added test. |
| #27 | Compare the kernel and bound reads, then inspect the local peer's received list. It contained the synthetic file text despite the public ceiling. |

**#28.** Run the exact command from [#28](https://github.com/demonking-mw/polyinference/issues/28) twice on the same fresh example state with Sol. The 694-character task produced a 734-character lookup including extra context. Both errors were `denied (capability_denied)` on `8b497461…`. The journal contained one model result and no MCP wire ID. The offline boundary test passed at 500 and reproduced at 501. With fresh state and explicit Exa, “Use web search for the official Python PEP that added zip(strict=True). Give the PEP and its URL.” returned PEP 618 with one successful tool call.

### Concurrent public search in Chromium

For each provider use a fresh copy of the workspace example. Set `web_search_provider` explicitly, `max_workers=8`, general to cloud and `cloud.max_inflight=3`. Open two tabs. Alternate tabs, clicking New chat → Simple → More → Allow public web search. Send each question without waiting. Open OS Monitoring, then each chat → View processes → Document lookup 1. The monitor calls this step **Local** even for external searches. Read the operation details for failures.

**Live ChatGPT Search, port 8793.** Install the browser extra. With Chrome absent from PATH I used Google's Chrome 159 package in the supported private fallback directory. Run `polyinference search setup examples/general-agents.v1.json`, sign in, choose Exit and run `search status` on the same config. It reported ready and unoccupied. Ask for one web search, PEP number, Python version and official link for strict zip. After failure, the user checked that the same profile still showed a signed-in account and exited again.

- Repeat strict zip and add dataclasses, pathlib, type hints, f-strings, dictionary union, assignment expressions and tomllib. All eight accepted in 10.0 s. Six waited in the MCP queue at one observation. Each had a distinct write key. The eight plus the first attempt failed with `no_access_token`, `not_started`, no retained holds. Status still said ready. Enrollment status alone did not establish a working browser session.
- Run `POLYINFERENCE_MCP_LIVE_CHATGPT=1 python -m pytest 'tests/test_general_agents.py::test_cli_chatgpt_search_receipts[live]'`. Simple and Research both failed the same way. This tests failure handling. A successful live conversation and its read-back remain unverified. I did not inspect credentials.

**Synthetic ChatGPT Search, port 8792.** Point `chatgpt_search_enrollment` to the successful fixture from the CLI test. Set `assistant_tail_text` to a 16 October schedule with Atlas/Cedar, Brook/Pine, Cove/Elm, Delta/Spruce, Echo/Ash, Field/Birch, Grove/Oak, Hill/Rose, Isle/Fir, Jet/Moss, Kite/Maple and Lake/Willow. Start at 09:30, spaced 45 minutes, doors ten minutes earlier. Ask for each workshop’s date, room, start and doors. Sol answered all 12 correctly in 4m11s after a 15.4s burst. Restart and reopen each chat. All 12 query hashes and receipt IDs matched their journal operations, with no repeats or holds. The identical directory cannot reveal swapped provider replies.

**Two projects sharing that synthetic account.** Start fresh servers on 8795 and 8796 using the same fixture directory. Alternate eight Simple searches in 2.35 s. For each ask for the room, date, start and door times, plus one calculation. Submit the separate budget questions above before answers arrive. Each OS showed three occupied cloud slots and two waiters.

- For Atlas, Delta, Lake and Kite, ask when to set up 25 minutes before doors. All times matched. Atlas named the room “Atlas” instead of Cedar. My wording “set up the Atlas room” could have led the model.
- For Jet, Grove, Echo and Cove, ask when a 35-minute shuttle should depart to arrive at opening. Jet, Echo and Cove answered correctly. Jet retried a model call after `NativeJobStopped` without repeating its search.
- **Grove stalled before send.** Chat showed Needs reconciliation even after restart. OS showed Idle, zero unconfirmed and no holds. The server logged `OperationalError`. The operation stayed prepared with an unsent queued MCP call and no account receipt. Seven of eight searches had terminal receipts. A controlled Chromium test held a write transaction on a disposable fixture ledger for two seconds during Send. It reproduced the stranded call. Without the lock the simulated browser failure settled cleanly. The original error's cause is unconfirmed.

**Live Exa, port 8794.** Send the first six Python questions above in 6.1 s. All six answers and URLs matched the official entries for [618](https://peps.python.org/pep-0618/), [557](https://peps.python.org/pep-0557/), [428](https://peps.python.org/pep-0428/), [484](https://peps.python.org/pep-0484/), [498](https://peps.python.org/pep-0498/) and [584](https://peps.python.org/pep-0584/), including target versions.

**New defect in cleanup and monitoring.** OS showed 18 successful operations and zero unconfirmed, yet the workspace awaited reconciliation. The last HTTP session's `delete_session` cleanup remained uncertain. Send “Draft a one-line reminder to sign the invoice before noon. No lookup is necessary.” without search, then the assignment expressions question with search. Both returned 202 and remained queued after a restart. The same cleanup button changed from the dictionary chat to the newest queued chat. The underlying session still identified the dictionary chat. A scripted HTTP 503 on DELETE reproduced the wrong link after just one successful search and one reminder. The live cause of the cleanup failure is unknown.

### Additional findings

- **Search defaults.** Repeat the short query without `--web-search-provider exa` on an unenrolled machine. Simple selected ChatGPT Search and exited 1 with an uncaught `FileNotFoundError` for the enrollment directory. Existing expected failures cover implicit and auto selection. A separate synthetic POST 503 test recorded a sent request as never started and released the account. No live 503 was attempted.
- **History gap.** In Agent Monitoring load Older invocations after 101 chats. Submit one more chat from another client. Invocation 2 disappeared, the older button stayed hidden and the chat API still returned it. The added Chromium test uses scripted model replies and real HTTP and SQLite.
- **Settings reference.** The [#20 PR observation](https://github.com/demonking-mw/polyinference/pull/21#issuecomment-7501752905) reproduced. Run `python -m pytest tests/test_context_safety.py::test_os_settings_reference_covers_every_exported_field`. It stops at missing `RuntimeConfig.web_search_provider`. Comparing every field in the seven tested models with `design-docs/simplified-os/AGENT_SETTINGS.md` also found `chatgpt_search_enrollment` missing. The schema generator check passed.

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
