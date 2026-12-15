# Browse and maintain the Obsidian graph

Open the [reading map](reading-map.canvas) for a fixed overview of the main routes.
Open **Graph view** for the complete note tree or **Open local graph** on a module
hub at depth 1–2 to follow its immediate links.

| Group | Color | Look here for |
| --- | --- | --- |
| Root README | Coral `#E05752` | Project entry point |
| Navigation | Gold `#C59122` | Agent instructions, setup, architecture, current work and fix history |
| OS runtime | Blue `#478BD0` | Kernel, processes, capabilities, storage and runtime contracts |
| Coding agent | Green `#4EAD54` | Workflows, assignments, repository policy and recovery |
| General agents | Indigo `#5163C7` | Four non-coding LangGraph programs and their OS V1 adapter |
| Inference | Teal `#269C89` | Providers, admission, context, retries and simulation |
| Scheduler | Violet `#9865CB` | Proposed scheduler policy and OS support |
| Use and operations | Orange `#CB7040` | Launch, configure, inspect, recover and export |
| Verification and tooling | Rose `#BA5990` | Tests, qualification and contributor tools |
| Records and research | Slate `#7A8798` | Implementation records, draft designs and run evidence |

Reserved for future modules: `#8E7047` (bronze) and `#7EAB29` (lime).

| To find | Enter in Obsidian Search |
| --- | --- |
| Pending work | `path:"development-docs/tasks/"` |
| A fix by ID | `path:"development-docs/FIXES.md" "FIX-0191"` |
| Inference and retry docs | `path:/^docs\/(guides|modules)\// file:(inference OR endpoint OR retry OR fallback)` |
| General agents | `path:"docs/modules/general-agents.md"` |
| Default cloud model | `path:"docs/guides/cloud-codex-default.md"` |
| ChatGPT Search MCP setup | `path:"docs/guides/chatgpt-search-mcp-setup.md"` |
| Scheduler implementation and MCP contract | `path:"docs/temporary/proposals/" file:(scheduler-implementation OR scheduler-mcp-contract)` |
| Scheduler pilot investment plan | `file:2026-12-01-scheduler-executive-plan` |
| Scheduler engineering reviews | `file:scheduler-plan-review` |
| Scheduler design requirements | `file:2026-12-15-scheduler-design-requirements` |
| Queue selection implementation guide | `file:2026-11-19-scheduler-queue-selection` |
| Scheduler designs and audit | `path:"docs/temporary/" file:scheduler` |
| MCP module and setup | `path:"docs/modules/mcp.md"` |
| MCP design and acceptance | `path:"design-docs/simplified-os/boundary/mcp.md"` |
| MCP tester instructions | `path:"docs/temporary/investigations/" file:mcp-tester-handoff` |
| Agent MCP integration and long waits | `path:"docs/temporary/investigations/" file:agent-mcp-integration` |
| MCP concurrency fixtures | `path:"docs/temporary/investigations/" file:mcp-pool-contention` |
| MCP implementation qualification | `path:"docs/temporary/investigations/" file:mcp-implementation-qualification` |
| Standalone ChatGPT CLI trace | `path:"docs/temporary/investigations/" file:standalone-chatgpt-cli` |
| MCP handoff review | `path:"docs/temporary/investigations/" file:mcp-handoff-review` |
| MCP design and first-release questions | `path:"docs/temporary/proposals/" file:mcp` |
| Built-in web search implementation guide | `path:"docs/temporary/proposals/" file:mcp-default-web-search` |
| ChatGPT web Search provider history | `path:"docs/temporary/proposals/" file:chatgpt-web-search` |
| Workspace UI design | `path:"docs/temporary/proposals/" file:chat-workspace` |
| Concurrent chat modification | `path:"docs/temporary/proposals/" file:ui-v2-concurrency` |
| Concurrent chat implementation, composer reference and design review | `path:"docs/temporary/" file:ui-v2-concurrent-chat` |
| Run reports | `path:"docs/temporary/investigations/" file:(run OR minecraft OR workspace-research)` |
| Issue #6 status investigation | `path:"docs/temporary/investigations/" file:issue-6-status` |

The [shared graph preset](obsidian-graph.json) limits the graph to project notes
and hides unresolved targets, orphans, tags and attachments. It uses shorter
links and more repulsion to keep connected notes close and branches readable.
Obsidian applies forces globally. The reading map uses fixed positions.

When adding, moving or changing ownership of notes, update the parent link and
`docs/file-tree.json`. Review the preset filter and color queries so every note
matches one group. Exclude new module paths from any broad archive query they
previously matched and use the spare colors. Update the reading map and search examples when important routes
change. Keep the README color exclusive to the repository root.

Validate the shared files with `python3 scripts/obsidian_graph.py --check`.
To refresh a local vault, quit Obsidian, run
`python3 scripts/obsidian_graph.py --apply` and reopen the vault. The script
preserves other graph keys and saves the original graph settings once as
`.obsidian/graph.before-polyinference.json`. The workspace and app settings
live separately. Review the graph and map in Obsidian after changing the layout.
