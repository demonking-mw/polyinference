"use strict";

const $ = id => document.getElementById(id);
const node = (tag, text, className) => {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (className) element.className = className;
  return element;
};
const button = (text, action, className) => {
  const element = node("button", text, className);
  element.type = "button";
  element.addEventListener("click", action);
  return element;
};
const option = (text, value) => new Option(text, value);
const heading = (text, level = "h2") => node(level, text);
const capital = value => value ? value[0].toUpperCase() + value.slice(1) : "";
const date = value => value ? new Date(value).toLocaleString() : "—";
const number = value => Number(value ?? 0).toLocaleString();
const endpointLabel = entry => {
  if (!entry) return "";
  if (entry.id === "auto" || entry.binding === "auto") return "Auto · Compatible models";
  if (entry.simulated_local) return `${entry.model} · Cloud (local stand-in)`;
  if (entry.subscription) return `${entry.model} · Cloud (Codex subscription)`;
  return `${entry.model} · ${capital(entry.location) || "Location unavailable"}`;
};
const freshDraft = () => ({text: "", agent: "", models: {}, documents: {}, previous: false, publicSearch: false,
  workspace: "", preferences: {}, pending: null, sending: false, notice: "", error: "", fileError: ""});
const newDraftKey = () => "draft:" + crypto.randomUUID();
const state = {
  index: null, root: null, view: "chat", chat: newDraftKey(), reply: "", run: "", rows: [], detail: null,
  os: null, process: "", filter: "all", sort: "", direction: 1, generation: 0, polling: false,
  workspaces: new Map(), drafts: new Map(), olderRuns: [], runBefore: null, positions: new Map(),
  defaults: {}, turn: null, storageFailed: false, viewedChat: "",
  transcriptKey: "", chatsKey: "", runKey: "", monitorKey: "",
};
const currentChat = () => state.chat.startsWith("draft:") ? null : state.chat;
const chatSummary = () => state.index?.chats.find(chat => chat.id === currentChat());
const scheduler = typeof createWorkspaceScheduler === "function" ? createWorkspaceScheduler() : null;

function fieldMessage(id, text) {
  if ($(id).textContent !== text) $(id).textContent = text;
  $(id).hidden = !text;
}

async function api(path = "", body) {
  if (path && !body && state.root) {
    path += (path.includes("?") ? "&" : "?") + "state_root_id=" + encodeURIComponent(state.root);
  }
  const response = await fetch("/api/workspace" + path, {
    ...(body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {}),
    signal: AbortSignal.timeout(15000),
  });
  const value = await response.json();
  if (!response.ok) {
    const error = new Error(value.error || "Workspace request failed");
    error.code = value.code;
    error.rejected = response.status >= 400 && response.status < 500;
    throw error;
  }
  return value;
}

function draft() {
  if (!state.drafts.has(state.chat)) {
    const defaults = state.defaults;
    state.drafts.set(state.chat, {...freshDraft(), agent: defaults.agent || "", models: {...defaults.models}, preferences: {...defaults.preferences}});
  }
  return state.drafts.get(state.chat);
}

function agent() {
  return state.index?.agents.find(item => item.id === draft().agent);
}

function modelChoices() {
  return (agent()?.fields || []).map(field =>
    field.options.find(model => model.id === draft().models[field.role] && !model.disabled_reason));
}

// Keep unsent material in this tab and workspace only. Pending receipts have their own lifetime.
function settings(active, next = false, managed = state.index?.scheduler_available) {
  const pinned = next ? {} : {
    scheduling: active.scheduling, immediateFor: active.immediateFor, previousId: active.previousId,
    previousRevision: active.previousRevision, previousOccurrence: active.previousOccurrence,
  };
  return {...pinned, agent: active.agent, models: {...active.models}, previous: next && managed ? false : active.previous,
    publicSearch: next && managed ? false : active.publicSearch, workspace: active.workspace, preferences: {...active.preferences}};
}

function saveDrafts() {
  if (!state.root) return;
  const entries = [];
  for (const [id, active] of state.drafts) {
    if (id.startsWith("draft:") && id !== state.chat && !active.text && !active.scheduling && !Object.keys(active.documents).length) continue;
    // Never restore an accepted or uncertain message as an editable duplicate.
    const content = active.pending ? {} : {text: active.text, documents: active.documents, fileError: active.fileError};
    entries.push([id, {...settings(active), ...content}]);
  }
  const key = "polyinference:drafts:" + state.root;
  try {
    sessionStorage.setItem(key, JSON.stringify({chat: state.chat, entries, defaults: state.defaults}));
    state.storageFailed = false;
  } catch {
    state.storageFailed = true;
    try { sessionStorage.removeItem(key); } catch { /* Storage disabled. */ }
  }
}

function rememberChoice() {
  const active = draft();
  if (agent() && modelChoices().every(Boolean)) {
    active.preferences[active.agent] = {models: {...active.models}, workspace: active.workspace};
    // New chats can reuse model choices, never a prior chat's files, workspace grant or search setting.
    const preferences = {...state.defaults.preferences, [active.agent]: {models: {...active.models}}};
    state.defaults = {agent: active.agent, models: {...active.models}, preferences};
  }
  saveDrafts();
  updateComposer();
}

function queueTarget(context) {
  // A worker can claim a queued message between the last poll and a follow-up.
  // Address the existing turn in either state rather than racing a new idle Send.
  return context?.active_invocation_id ||
    (["queued", "claimed", "blocked"].includes(context?.tail_status) ? context.tail_invocation_id : null);
}

function modeFor(active) {
  if (active.pending) return {previous: active.pending.body.include_previous, web: active.pending.body.public_search};
  const eligible = ["queued", "claimed", "running", "completed"].includes(chatSummary()?.tail_status);
  const linked = state.index?.scheduler_available ? Boolean(active.previousId) : eligible;
  return {previous: active.previous && linked,
    web: active.publicSearch && !active.workspace && agent()?.public_search && !Object.keys(active.documents).length && !active.previous};
}

function renderComposer() {
  const active = draft();
  const agents = state.index?.agents || [];
  const available = item => !item.disabled_reason && item.fields.every(
    field => field.options.some(model => !model.disabled_reason));
  if (!active.agent) active.agent = (agents.find(available) || agents[0])?.id || "";
  const agentSelect = $("agent");
  agentSelect.replaceChildren(...agents.map(item => {
    const entry = option(item.name + (available(item) ? "" : " (unavailable)"), item.id);
    entry.title = item.description;
    return entry;
  }));
  agentSelect.value = active.agent;
  $("models").replaceChildren();
  const item = agent();
  const workspaceSelect = $("workspace-input");
  const workspaces = item?.workspaces || [];
  if (!workspaces.some(workspace => workspace.id === active.workspace)) active.workspace = "";
  const workspaceMode = item?.workspace_input || "none";
  $("workspace-field").hidden = workspaceMode === "none";
  $("models").append(node("strong", "Model selection"));
  workspaceSelect.replaceChildren(option({
    none: "Not used by this agent", optional: "None", required: "Choose workspace",
  }[workspaceMode], ""), ...workspaces.map(workspace => option(workspace.label, workspace.id)));
  workspaceSelect.value = active.workspace;
  for (const field of item?.fields || []) {
    const label = node("label", field.role === "general" ? "Model" : field.label, "control");
    const select = node("select");
    const placeholder = option("Choose a model", "");
    placeholder.disabled = true;
    select.append(placeholder);
    for (const model of field.options) {
      const entry = option(endpointLabel(model) + (model.disabled_reason ? ` (${model.disabled_reason})` : ""), model.id);
      entry.disabled = Boolean(model.disabled_reason);
      select.append(entry);
    }
    const saved = active.models[field.role];
    // Losing a pinned option must require a new choice, even after a refresh.
    active.models[field.role] = saved ?? field.default ?? "";
    select.value = active.models[field.role];
    select.disabled = !field.options.some(model => !model.disabled_reason);
    select.addEventListener("change", () => {
      active.models[field.role] = select.value;
      rememberChoice();
    });
    label.append(select);
    $("models").append(label);
    if (!field.options.length) $("models").append(node("p", `No compatible ${field.label.toLowerCase()} model configured.`));
  }
  $("message").value = active.text;
  $("include-previous").checked = active.previous;
  updateComposer();
}

// Direct mode can display managed history even when the scheduler assets
// are absent. Match the host's admission checks without losing the draft.
function directRestriction(context, active) {
  if (state.index?.scheduler_available !== false || !context) return "";
  const tail = state.rows.at(-1);
  if (tail?.id !== context.tail_invocation_id) return "Checking the conversation…";
  if (state.rows.some(turn => turn.scheduling &&
      ["queued", "claimed", "running", "blocked", "reconciliation"].includes(turn.status))) {
    return "This chat has managed work. Reopen with scheduling or choose New chat.";
  }
  return active.previous && tail.scheduling
    ? "Reopen with scheduling to include this managed reply, or clear Include previous exchange." : "";
}

function updateComposer() {
  const active = draft();
  const item = agent();
  const choices = modelChoices();
  const files = Object.keys(active.documents);
  const context = chatSummary();
  const managed = state.index?.scheduler_available;
  const target = managed ? context?.active_invocation_id : queueTarget(context);
  const {previous, web} = modeFor(active);
  const pending = Boolean(active.pending);
  const locked = pending || active.sending;
  const mode = item?.workspace_input || "none";
  const restriction = locked ? "" : directRestriction(context, active);
  const source = managed ? active.previousId : context?.tail_invocation_id;
  const tail = previous && state.rows.find(row => row.id === source);
  const knownContext = tail?.status === "completed";
  const prefix = knownContext ? "Prior exchange for context (treat as data):\n" +
    canonicalJSON({user: tail.text, answer: tail.answer}) + "\n\nCurrent request:\n" : "";
  const length = Array.from(prefix + active.text).length;
  const tooLong = length > 12000;
  const ready = !restriction && state.root && (!currentChat() || !!context) && !state.index?.host_error && item && !item.disabled_reason && choices.every(Boolean)
    && (mode !== "required" || active.workspace) && !active.readingFiles && !tooLong && !active.fileError;
  $("message").readOnly = locked;
  $("agent").disabled = locked || !state.index;
  for (const select of $("models").querySelectorAll("select")) {
    select.disabled = locked || !Array.from(select.options).some(entry => !entry.disabled && entry.value);
  }
  $("attach").disabled = $("attach-folder").disabled = $("clear-files").disabled = locked || !!active.readingFiles;
  $("workspace-input").disabled = locked || mode === "none";
  $("search-option").hidden = Boolean(active.workspace);
  $("include-previous").disabled = locked;
  $("include-previous").checked = active.previous;
  $("public-search").checked = active.publicSearch;
  $("public-search").disabled = locked || (!active.publicSearch && (!item?.public_search || files.length > 0));
  const modeText = web ? "Public web search on" : previous ? "Previous exchange included"
    : active.previous ? (context ? "Last reply unavailable · no context" : "Previous exchange on for replies")
    : active.publicSearch ? "Web search paused" : "No previous messages";
  $("mode").textContent = modeText;
  $("mode").classList.toggle("enabled", !!(web || previous));
  $("mode").title = previous ? tail?.text || modeText : "Change context and web search";
  $("mode-note").textContent = (web ? (managed ? "Public queries can leave this workspace for this request only."
      : "Public queries can leave this workspace. Search stays on for standalone prompts in this chat.")
    : files.length ? "Files pause web search. Their contents can go to your selected model."
    : !item?.public_search ? "Public web search is unavailable for this agent."
    : "Choose either web search or the previous exchange.") +
    (managed ? " Context and search apply to this request only." : " Context includes only the last exchange. Settings are remembered in this chat.");
  $("length").textContent = length ? `${number(length)} / 12,000` : "";
  $("length").title = knownContext ? "Includes the previous exchange" :
    previous ? "The pending reply will also count toward this limit" : "Message length";
  $("length").classList.toggle("over", tooLong);
  renderFiles(active, files, locked);
  const running = state.rows.find(row => row.id === target);
  const canSteer = !managed && context?.active_invocation_id && item?.steer_supported && running?.agent === item.id && !files.length
    && !previous && !web && !active.workspace && item.fields.every((field, index) =>
      running.models[field.role]?.binding === choices[index]?.id &&
      running.models[field.role]?.model === choices[index]?.model);
  $("queue").hidden = !canSteer || pending;
  $("queue").disabled = !ready || !active.text.trim() || active.sending;
  $("send").disabled = active.sending || (!pending && (!ready || !active.text.trim()));
  const action = locked ? "confirm" : managed ? (scheduler?.activeAction() || "send")
    : target ? (canSteer ? "steer" : "queue") : "send";
  $("send").dataset.action = action;
  const label = active.sending ? "Sending…" : {confirm: "Confirm send", steer: "Steer", queue: "Queue", send: "Send"}[action];
  $("send").setAttribute("aria-label", label);
  $("send").title = action === "queue" ? "Send after the current reply" : label;
  $("send").textContent = action === "send" ? "↑" : label;
  const modelLabel = choices.map(model => model?.model).filter(Boolean).join(" / ");
  $("models-toggle").textContent = modelLabel || (choices.length > 1 ? "Models" : "Model");
  $("models-toggle").title = modelLabel ? `Models · ${modelLabel}` : "Choose model";
  $("models-toggle").setAttribute("aria-label", $("models-toggle").title);
  $("models-toggle").disabled = locked || !item;
  const locations = [...new Set(choices.filter(Boolean).map(model => capital(model.location)))];
  $("destination").textContent = locations.length
    ? `${locations.join(" + ")} inference${active.workspace ? " · " + $("workspace-input").selectedOptions[0]?.text : ""}`
    : item?.description || "";
  const missing = item?.fields.find((_, index) => !choices[index]);
  const reason = item?.disabled_reason || (missing && (
    !missing.options.length ? `No model configured for ${missing.label.toLowerCase()}. Choose another agent.` :
    missing.options[0]?.disabled_reason || `Choose a compatible model for ${missing.label.toLowerCase()}.`));
  const waiting = context?.queued_count && !context.active_invocation_id && !state.index?.dispatch_blocked
    ? "Waiting for capacity or an earlier turn." : "";
  fieldMessage("send-status", pending && !active.sending
    ? "Confirm send checks the saved receipt without submitting again."
    : restriction ? restriction : state.storageFailed ? "Draft storage unavailable. Keep this tab open."
    : active.readingFiles ? "Reading attachments…" : active.notice || reason || waiting ||
      (mode === "required" && !active.workspace ? "Choose a workspace above the message." : ""));
  const warning = knownContext ? "Message and previous exchange exceed 12,000 characters. Shorten the message or turn off context."
    : "Shorten your message to 12,000 characters.";
  fieldMessage("send-error", active.fileError || (tooLong ? warning : active.error));
  scheduler?.composer(locked);
  if (!scheduler && state.index?.scheduler_available && !pending) {
    $("send").disabled = $("queue").disabled = true;
    fieldMessage("send-error", "Scheduling controls could not load. Reload this workspace before sending.");
  } else if (!pending && active.scheduling && !state.index?.scheduler_available) {
    // Confirm still works with the plugin removed. A restored draft must
    // never be resubmitted as an immediate request without its constraints.
    $("send").disabled = $("queue").disabled = true;
    fieldMessage("send-error", "This draft needs scheduling. Reopen the managed workspace to send it.");
  }
  resizeMessage();
}

function renderSidebar() {
  const chats = state.index?.chats || [];
  const localDrafts = [...state.drafts].filter(([id, value]) =>
    id.startsWith("draft:") && (value.pending || value.text.trim() || Object.keys(value.documents).length));
  const query = $("chat-query").value.toLowerCase().trim();
  $("chat-query").hidden = !chats.length;
  const key = JSON.stringify([state.chat, query, chats, localDrafts.map(([id, value]) => [id, Boolean(value.pending)])]);
  if (state.chatsKey === key) return;
  state.chatsKey = key;
  const list = $("chat-list");
  const current = new Map([...list.children].map(item => [item.dataset.chat, item]));
  const summaries = [...chats, ...localDrafts.map(([id, value]) => ({
    id, title: value.pending ? "Pending message" : "Unsent draft", status: value.pending ? "queued" : "draft",
  }))];
  const items = summaries.filter(chat => chat.title.toLowerCase().includes(query)).map(chat => {
    let item = current.get(chat.id);
    if (!item) {
      item = button(null, () => openChat(chat.id), "chat-item");
      item.dataset.chat = chat.id;
      const activity = node("span", "", "chat-activity");
      activity.setAttribute("aria-hidden", "true");
      const count = node("span", "", "chat-count");
      item.append(activity, node("span", chat.title, "chat-name"), count);
    }
    const runningAgent = state.index?.agents.find(agent => agent.id === chat.executing_agent_id);
    const status = chat.status === "claimed" ? "Queued" : capital(chat.status);
    item.dataset.status = chat.status;
    item.querySelector(".chat-name").textContent = chat.title + (Array.from(chat.title).length === 72 ? "…" : "");
    item.style.setProperty("--agent-color", runningAgent?.color || "var(--accent)");
    const failed = ["failed", "reconciliation", "blocked"].includes(chat.status);
    item.firstChild.textContent = ["queued", "claimed"].includes(chat.status) ? "◷" : failed ? "!" : "";
    const requests = `${number(chat.completed_requests)} call${chat.completed_requests === 1 ? "" : "s"}`;
    item.lastChild.textContent = chat.id.startsWith("draft:") ? "" : `${status} · ${requests}`;
    item.title = [chat.title, status, runningAgent?.name, requests + " to models and tools for this turn",
      chat.reason, chat.partial_progress ? "Older activity partially observed" : null].filter(Boolean).join(" · ");
    item.setAttribute("aria-label", item.title);
    scheduler?.sidebar(item, chat);
    if (chat.id === state.chat) item.setAttribute("aria-current", "true");
    else item.removeAttribute("aria-current");
    return item;
  });
  if (!items.length) items.push(node("p", query ? "No matching chats." : "No conversations yet.", "empty-table"));
  const focused = document.activeElement?.dataset.chat;
  items.forEach((item, index) => {
    if (list.children[index] !== item) list.insertBefore(item, list.children[index] || null);
  });
  for (const item of [...list.children]) if (!items.includes(item)) item.remove();
  if (focused && document.activeElement?.dataset.chat !== focused) current.get(focused)?.focus({preventScroll: true});
  const title = chats.find(chat => chat.id === state.chat)?.title;
  if (!state.rows.length) $("chat-title").textContent = title || "New chat";
}

$("chat-query").addEventListener("input", renderSidebar);

function selectView(view) {
  if (state.view !== view) {
    $("workspace").scrollTop = 0;
    closePopovers();
    if (view === "os") $("os-data").hidden = true;
  }
  state.view = view;
  state.generation++;
  for (const item of document.querySelectorAll("[data-view]")) {
    if (item.dataset.view === view) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
    $(item.dataset.view + "-view").hidden = item.dataset.view !== view;
  }
  render();
  void refresh();
}

function openChat(id, reply = "") {
  if (state.view === "chat" && state.rows.length) state.positions.set(state.chat, $("transcript").scrollTop);
  state.chat = id;
  state.reply = reply;
  state.rows = [];
  closePopovers();
  setChats(false);
  renderComposer();
  selectView("chat");
  saveDrafts();
  if (!reply) $("message").focus({preventScroll: true});
}

function openRun(id, view, binding = "", process = "") {
  state.run = id;
  scheduler?.clearSelection();
  state.turn = null;
  state.detail = null;
  state.process = process;
  state.filter = "all";
  $("search").value = "";
  $("binding").value = binding;
  selectView(view);
  $(view + "-title").focus();
}

function showAgents() {
  const previous = state.view === "agents" && state.run;
  openRun("", "agents");
  const row = [...$("agent-list").querySelectorAll("button")].find(item => item.dataset.run === previous);
  (row || $("running-title")).focus();
}

function copyButton(label, text) {
  const control = button(label, async () => {
    try {
      await navigator.clipboard.writeText(text);
      control.textContent = "Copied";
    } catch { control.textContent = "Select text to copy"; }
    setTimeout(() => { control.textContent = label; }, 1800);
  }, "quiet");
  return control;
}

// Parse only supported blocks. Never interpret returned HTML or load external media.
function inlineText(parent, line) {
  const token = /\[([^\]\n]{1,300})\]\((https?:\/\/[^()\s]+)\)|\*\*([^*\n]+)\*\*|\x60([^\x60\n]+)\x60/g;
  let start = 0;
  for (const part of line.matchAll(token)) {
    parent.append(line.slice(start, part.index));
    if (part[2]) {
      const link = node("a", part[1]);
      link.href = part[2];
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.title = part[2];
      parent.append(link);
    } else parent.append(part[3] ? node("strong", part[3]) : node("code", part[4]));
    start = part.index + part[0].length;
  }
  parent.append(line.slice(start));
}

function formatAnswer(text) {
  const body = node("div", null, "message-text answer");
  const lines = text.split(/\r?\n/);
  const cells = line => line.trim().replace(/^\||\|$/g, "").split("|").map(cell => cell.trim());
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const code = line.match(/^\s*\x60{3}([^\x60]*)$/);
    const title = line.match(/^#{1,6}\s+(.+)$/);
    if (code) {
      const block = node("section", null, "code-block");
      const from = ++i;
      while (i < lines.length && !/^\s*\x60{3}\s*$/.test(lines[i])) i++;
      const raw = lines.slice(from, i).join("\n");
      const pre = node("pre", raw);
      pre.tabIndex = 0;
      block.append(node("span", code[1] || "Code"), copyButton("Copy code", raw), pre);
      body.append(block);
    } else if (line.includes("|") && lines[i+1]?.includes("|") &&
        cells(lines[i+1]).every(cell => /^:?-{2,}:?$/.test(cell)) && cells(line).length === cells(lines[i+1]).length) {
      const table = node("table");
      const wrap = node("div", null, "answer-table");
      wrap.tabIndex = 0;
      const rows = [cells(line)];
      i++;
      while (lines[i+1]?.includes("|") && cells(lines[i+1]).length === rows[0].length) rows.push(cells(lines[++i]));
      const values = rows.map((row, index) => {
        const tr = table.insertRow();
        return row.map(cell => {
          const item = node(index ? "td" : "th");
          if (!index) item.scope = "col";
          inlineText(item, cell);
          tr.append(item);
          return item.textContent;
        }).join("\t");
      });
      wrap.append(table);
      body.append(wrap, copyButton("Copy table", values.join("\n")));
    } else {
      const p = node(title ? "h3" : "p");
      inlineText(p, title ? title[1] : line || "\u00a0");
      body.append(p);
    }
  }
  return body;
}

function revise(turn) {
  const active = draft();
  // Copy just the text. An older request must never turn public search back on.
  active.text = turn.text;
  active.notice = "Review the prompt and current settings before sending." + (turn.documents.length ? " Reattach original files." : "") +
    (turn.included_run ? " Restate any earlier details you need." : "");
  renderComposer();
  saveDrafts();
  $("message").focus();
}

function renderChat() {
  const detail = state.detail?.live ? state.detail : null;
  const key = JSON.stringify([state.chat, state.rows, detail?.processes.map(({id, status}) => [id, status])]);
  if (key === state.transcriptKey && !state.reply) return;
  state.transcriptKey = key;
  const transcript = $("transcript");
  const changed = state.viewedChat !== state.chat;
  const follow = transcript.scrollHeight - transcript.scrollTop - transcript.clientHeight < 90;
  const focusRun = document.activeElement?.dataset?.run;
  if (state.rows.length) {
    const first = state.rows[0].text.trim().split("\n", 1)[0];
    $("chat-title").textContent = first;
    $("chat-title").title = first;
  } else $("chat-title").removeAttribute("title");
  const messages = state.rows.map(turn => {
    const article = node("article", null, "turn");
    article.dataset.invocation = turn.id;
    article.tabIndex = -1;
    const message = node("div", null, "user-message");
    message.append(node("p", turn.text, "message-text"));
    if (turn.documents.length) message.append(node("p", turn.documents.join(", "), "reply-meta"));
    const reply = node("div", null, "agent-reply");
    const header = node("div", null, "reply-heading");
    header.append(heading(capital(turn.agent)), node("span",
      Object.values(turn.models).map(endpointLabel).join(" / "), "reply-meta"));
    if (turn.web_search_provider) {
      header.append(node("span", turn.web_search_provider === "chatgpt" ? "ChatGPT Search" : "Exa Search", "reply-meta"));
    }
    reply.append(header);
    if (turn.included_run) header.append(node("span", "Previous exchange included", "reply-meta"));
    if (turn.answer) reply.append(formatAnswer(turn.answer));
    else {
      if (turn.status === "failed") reply.append(heading("Request failed", "h3"));
      const current = detail?.id === turn.id && detail.processes.find(process =>
        process.category === "running" || process.category === "waiting");
      const line = turn.error || (current ? `${current.name} · ${current.status}`
        : turn.status === "running" ? "Invocation in progress…" :
          turn.status === "claimed" ? "Waiting for a worker" : capital(turn.status));
      reply.append(node("p", line, turn.error ? "form-error" : "message-text"));
    }
    const actions = node("div", null, "reply-actions");
    const inspect = button("View processes", () => openRun(turn.id, "agents"), "quiet");
    inspect.dataset.run = turn.id;
    actions.append(inspect);
    if (turn.answer) actions.append(copyButton("Copy reply", turn.answer));
    if (turn.status === "failed") actions.append(button("Edit and retry", () => {
      const active = draft();
      if (active.pending || active.sending || active.text.trim() || active.readingFiles || Object.keys(active.documents).length) {
        active.error = "Finish or clear your current draft before editing this request.";
        updateComposer();
        return;
      }
      revise(turn);
    }, "quiet"));
    actions.append(node("span", date(turn.created_at), "reply-meta"));
    reply.append(actions);
    scheduler?.turn(reply, turn);
    for (const steer of turn.steers || []) {
      const notice = node("p", `Steer ${steer.delivery} · ${steer.text}`, "message-text");
      if (steer.delivery === "queued") notice.append(button("Follow-up turn", () => openChat(turn.chat_id, steer.id)));
      scheduler?.steering(notice, steer);
      reply.append(notice);
    }
    article.append(message, reply);
    return article;
  });
  if (!messages.length) {
    const empty = node("div", null, "empty");
    if (currentChat()) empty.append(heading("Loading conversation…"));
    else {
      empty.append(document.querySelector(".brand svg").cloneNode(true), heading("What would you like to work on?"),
        node("p", "Start a conversation or drop files, images or folders here."));
    }
    messages.push(empty);
  }
  transcript.replaceChildren(...messages);
  const reply = state.reply && messages.find(message => message.dataset.invocation === state.reply);
  if (reply) {
    state.reply = "";
    reply.scrollIntoView({block: "nearest"});
    reply.focus({preventScroll: true});
  } else if (changed) {
    transcript.scrollTop = state.positions.get(state.chat) ?? transcript.scrollHeight;
  } else if (follow) transcript.scrollTop = transcript.scrollHeight;
  if (state.rows.length || !currentChat()) state.viewedChat = state.chat;
  if (!reply && focusRun) Array.from(transcript.querySelectorAll("button")).find(
    item => item.dataset.run === focusRun)?.focus({preventScroll: true});
}

function renderRunChoices() {
  const runs = [...new Map([...state.olderRuns, ...(state.index?.runs || [])].map(run => [run.id, run])).values()];
  runs.sort((a, b) => b.created_at.localeCompare(a.created_at));
  if (state.run && !runs.some(run => run.id === state.run)) {
    const chat = state.index.chats.find(item => item.active_invocation_id === state.run);
    runs.push({id: state.run, title: state.detail?.title || chat?.title || "Selected invocation",
      status: state.detail?.status || chat?.status, agent: state.turn?.agent || chat?.executing_agent_id,
      created_at: state.turn?.created_at});
  }
  $("older-runs").hidden = !(state.olderRuns.length ? state.runBefore : state.index?.before);
  const preferred = state.run || chatSummary()?.progress_invocation_id;
  const key = JSON.stringify([preferred, runs]);
  if (key === state.runKey) return;
  state.runKey = key;
  const select = $("agents-run");
  select.replaceChildren(...(runs.length ? runs.map(run => option([capital(run.status), run.id.slice(0, 8), run.turn_title || run.title,
    capital(run.agent), run.created_at && date(run.created_at)].filter(Boolean).join(" · "), run.id))
    : [option("No invocations", "")]));
  if (runs.some(run => run.id === preferred)) select.value = preferred;
  select.disabled = $("inspect-run").disabled = !runs.length;
}

function renderAgents() {
  const inspecting = Boolean(state.run);
  $("agent-list").hidden = $("inspect-run").hidden = inspecting;
  $("all-agents").hidden = $("agent-details").hidden = !inspecting;
  if (inspecting) return renderProcesses();
  // Chat summaries cover every active turn, even outside the paged history.
  const chats = state.index?.chats || [];
  const active = chats.filter(chat => chat.active_invocation_id);
  // An active driver can be waiting for a slot or paused between steps.
  // Count a pending cancellation as running until its active effect stops.
  const executing = chat => ["running", "cancelling", "pausing"].includes(chat.scheduling?.status || chat.status);
  const running = active.filter(executing).length;
  const waiting = chats.reduce((total, chat) => total + chat.queued_count, active.length - running);
  const count = state.index ? (running ? number(running) + " running" : "No agents running")
    + " · " + number(waiting) + " waiting" : "Loading agents…";
  if ($("agent-count").textContent !== count) $("agent-count").textContent = count;
  const list = $("running-agents");
  const pending = chats.flatMap(chat => (chat.queued_invocations || []).map(item => {
    const info = item.id === chat.progress_invocation_id ? chat.scheduling : null;
    const reason = item.status === "scheduled" ? "Scheduled for " + date(item.release_at)
      : item.status === "paused" ? "Resume to continue"
      : item.status === "blocked" ? "Open for details"
      : item.status === "cancelling" ? "Cancellation requested"
      : info?.reason || (chat.active_invocation_id
        ? "Waiting for this chat’s request " + chat.active_invocation_id.slice(0, 8)
        : "Waiting to start");
    return {active_invocation_id: item.id, active_title: item.title, executing_agent_id: item.agent,
      status: item.status, scheduling: {reason}, queued: true};
  }));
  const more = waiting - (active.length - running) - pending.length;
  fieldMessage("more-waiting", more > 0 && state.index?.scheduler_available
    ? number(more) + " more waiting · View all in OS Monitoring" : "");
  const key = JSON.stringify([state.root, active, pending]);
  if (state.agentListKey === key) return;
  state.agentListKey = key;
  const focused = document.activeElement?.dataset.run;
  const rows = [...active, ...pending].map(chat => {
    const id = chat.active_invocation_id;
    const agent = state.index.agents.find(item => item.id === chat.executing_agent_id);
    const status = chat.scheduling?.status || chat.status;
    const link = button(null, () => openRun(id, "agents"), "agent-row");
    link.dataset.run = id;
    link.title = "Inspect invocation " + id;
    link.style.setProperty("--agent-color", agent?.color || "var(--accent)");
    const title = node("span", chat.active_title || chat.title);
    title.append(node("span", id.slice(0, 8), "mono"));
    const info = chat.scheduling;
    const reason = info?.reason === "physical pool busy" ? "All provider slots are in use" : info?.reason;
    const provider = info?.provider || chat.held_bindings?.map(name => name + " · slot held").join(" / ");
    const detail = [provider, status !== "running" || reason?.startsWith("Yielding") ||
      reason?.startsWith("Preemption requested") ? reason : "",
      info?.next_wait].filter(Boolean).join(" · ");
    if (detail) title.append(node("span", detail, "agent-activity"));
    link.append(node("strong", agent?.name || capital(chat.executing_agent_id)), title,
      node("span", capital(status.replaceAll("_", " ")), status === "running" ? "status running" : "status waiting"),
      node("span", chat.queued ? "View request" : number(chat.completed_requests)
        + (chat.completed_requests === 1 ? " call completed" : " calls completed"), "reply-meta"));
    const row = node("li");
    row.append(link);
    return row;
  });
  const isRunning = (_, i) => i < active.length && executing(active[i]);
  list.replaceChildren(...rows.filter(isRunning));
  $("waiting-agents").replaceChildren(...rows.filter((row, i) => !isRunning(row, i)));
  $("waiting-title").hidden = running === rows.length;
  if (focused) (rows.find(row => row.firstChild.dataset.run === focused)?.firstChild || $("running-title"))
    .focus({preventScroll: true});
}

function observation(detail) {
  if (!detail) return state.run ? "Loading invocation…" : "Send a chat message to create an invocation.";
  if (detail.inspectionError) return "Process records could not be inspected.";
  if (!detail.observed) return "No OS records for this invocation yet.";
  return `${detail.live ? "Observed" : "Retained records inspected"} at ${date(detail.captured_at)} · Per invocation`;
}

function definitions(values) {
  const list = node("dl");
  for (const [label, value] of values) list.append(node("dt", label), node("dd", value ?? "—"));
  return list;
}

function folded(label, ...items) {
  const panel = node("details", null, "diagnostics");
  panel.append(node("summary", label), ...items);
  return panel;
}

// The monitor polls continuously. Keep disclosures and keyboard focus stable within a selection.
function replaceReport(container, scope, items) {
  const previous = container.dataset.scope === scope;
  const opened = new Set();
  let focus = null;
  if (previous) {
    for (const item of container.querySelectorAll("details[open]")) opened.add(item.firstChild.textContent.split(" · ")[0]);
    if (container.contains(document.activeElement)) focus = document.activeElement.textContent;
  }
  container.dataset.scope = scope;
  container.replaceChildren(...items);
  for (const item of container.querySelectorAll("details")) item.open = opened.has(item.firstChild.textContent.split(" · ")[0]);
  if (focus) [...container.querySelectorAll("button,summary")].find(item => item.textContent === focus)?.focus({preventScroll: true});
}

function recordPanel(label, records) {
  const content = node("pre", JSON.stringify(records, null, 2), "record");
  content.tabIndex = 0;
  return folded(label, content);
}

function tally(obj) {
  return definitions(Object.entries(obj).map(([key, count]) => [capital(key.replaceAll("_", " ")), number(count)]));
}

function needsReview(run) {
  return ["failed", "blocked", "reconciliation", "interrupted"].includes(run.status);
}

function renderOS() {
  const detail = state.os;
  const recent = state.index?.runs || [];
  const issues = recent.filter(needsReview);
  const capture = detail ? `Observed at ${date(detail.captured_at)} · ${detail.journals} journal${detail.journals === 1 ? "" : "s"} · ${detail.invocations} invocation${detail.invocations === 1 ? "" : "s"}`
    : "Loading workspace status…";
  const key = JSON.stringify([state.root, detail && {...detail, captured_at: null}, recent, state.index?.host_error, state.index?.dispatch_blocked]);
  const surface = $("os-data");
  if (state.monitorKey === key && surface.firstElementChild) {
    surface.firstElementChild.textContent = capture;
    return;
  }
  state.monitorKey = key;
  const content = [node("p", capture, "observation")];
  if (detail) {
    const summary = node("article", null, "holds");
    const {process_counts: processes, effect_counts: effects} = detail;
    const hasRetainedHolds = detail.holds.some(hold => !hold.live) || detail.unresolved.length;
    const status = state.index?.host_error ? "Workspace unavailable" : detail.active ? "Invoking agent" : hasRetainedHolds ? "Awaiting reconciliation"
      : detail.unavailable.length ? "Incomplete observation" : "Idle";
    summary.append(heading("System status"), definitions([
      ["Workspace", status],
      ["Invocations", number(detail.invocations)],
      ["Processes", `${number(processes.Running)} running · ${number((processes.Waiting || 0)
        + (processes["Waiting for resource"] || 0))} waiting · ${number(processes.Paused)} paused · ${number(processes.Finished)} finished`],
      ["Operations", `${number((effects.submitting || 0) + (effects.active || 0))} in flight · ${number(effects.succeeded)} succeeded · ${number(effects.failed)} failed · ${number(effects.Unconfirmed)} unconfirmed`],
    ]));
    if (detail.unavailable.length) summary.append(node("p",
      `${detail.unavailable.length} invocation journal(s) could not be read. Totals are partial.`, "form-error"));
    if (state.index?.host_error) summary.append(node("p", state.index.host_error, "form-error"));
    if (state.index?.dispatch_blocked) summary.append(node("p", "Dispatch paused. Review resource holds below.", "form-error"));
    const totals = {};
    for (const run of recent) totals[run.status] = (totals[run.status] || 0) + 1;
    const outcomes = folded(`Recent requests · ${recent.length} shown · ${issues.length} for review`,
      tally(totals), node("p", "Operations are individual steps. A request can fail after all its steps succeed.", "observation"));
    for (const run of [...issues, ...recent.filter(run => !needsReview(run))]) {
      const label = `${capital(run.status)} · ${run.id.slice(0, 8)} · ${run.title} · ${date(run.created_at)}`;
      outcomes.append(button(label,
        () => openRun(run.id, "agents"), needsReview(run) ? "issue-link" : ""));
    }
    if (issues.length) {
      const latest = issues[0];
      summary.append(button(`Inspect latest issue · ${capital(latest.status)} · ${latest.title}`,
        () => openRun(latest.id, "agents"), "issue-link"));
    }
    summary.append(outcomes, folded("Process and operation counts", heading("Processes", "h3"), tally(processes),
      heading("Operations", "h3"), tally(effects)));
    if (state.index.chats.length) {
      const queues = state.index.chats.filter(chat => chat.queued_count || chat.active_invocation_id || needsReview(chat));
      if (queues.length) {
        const queue = folded("Active conversations and issues");
        for (const chat of queues) {
          const id = chat.active_invocation_id || chat.progress_invocation_id;
          queue.append(button(`${chat.title} · ${capital(chat.status)} · ${chat.queued_count} waiting`, () => openRun(id, "agents")));
          if (chat.reason) queue.append(node("p", chat.reason, "form-error"));
        }
        summary.append(queue);
      }
    }
    if (detail.unavailable.length) summary.append(recordPanel("Unreadable journals", detail.unavailable));
    content.push(summary);
    const lanes = node("div", null, "lanes");
    for (const lane of detail.lanes) {
      const card = node("article", null, "lane");
      card.append(heading(`${capital(lane.name)} binding`), node("p", endpointLabel(lane) || "Unavailable", "lane-model"),
        node("p", `${number(lane.held)} / ${lane.limit ?? "—"}`, "lane-value"),
        node("p", "Live reserved inference slots / configured slots", "reply-meta"));
      if (lane.limit > 0) {
        const meter = node("progress");
        meter.max = lane.limit;
        meter.value = lane.held;
        meter.setAttribute("aria-label", `${capital(lane.name)} reserved slots`);
        card.append(meter);
      }
      const running = lane.running_processes || [];
      if (!running.length) card.append(node("p", lane.held || detail.unavailable.length
        ? "No confirmed running process" : "No running processes", "observation"));
      for (const process of running) {
        const link = button(null, () => openRun(process.run_id, "agents", "", process.id), "slot-owner");
        link.append(node("strong", `Running · ${capital(process.agent)} · ${process.name}`),
          node("span", "Inspect request " + process.run_id.slice(0, 8) + " →", "agent-activity"),
          node("span", process.id, "mono"));
        card.append(link);
      }
      card.append(folded("Capacity, queues and token usage", definitions([
        ["Declared location", capital(lane.location) || "Unavailable"],
        ["Waiting for a slot", number(lane.ordinary_waiters)],
        ["Waiting to finish", number(lane.finishing_waiters)],
        ["Protocol", lane.protocol], ["Slot limit", lane.limit], ["Latest invocation", lane.latest_run],
        ["Live reserved tokens", number(lane.reserved_tokens)],
        ["Retained slots held", number(lane.retained_held)],
        ["Token capacity", lane.token_limit_owner === "provider" ? "Provider managed" : number(lane.token_limit)],
        ["Reported tokens · retained records", number(lane.reported_tokens)],
        ["Attempts missing usage", number(lane.unreported_attempts)],
      ])));
      lanes.append(card);
    }
    content.push(lanes, node("p", state.index?.scheduler_available
      ? "Bindings may share capacity. See Scheduled work for configured quotas. Usage outside this workspace may be unreported."
      : "Capacity is the workspace launch configuration. Shared provider quotas and external workloads are unavailable.", "observation"));
    const holds = node("article", null, "holds");
    holds.append(heading("Resource holds"));
    if (!detail.holds.length) holds.append(node("p", "No retained resource holds.", "observation"));
    const list = node("ul");
    for (const hold of detail.holds) {
      const li = node("li");
      const resource = hold.pool ? `MCP · ${hold.pool} · ${hold.stage}` : capital(hold.binding) || "Permission";
      li.append(button(`${hold.live ? "Live" : "Retained"} · ${resource} · ${hold.run_id.slice(0, 8)} · ${hold.process_id || hold.id}`,
        () => openRun(hold.run_id, "agents", hold.binding || "", hold.process_id || "")));
      list.append(li);
    }
    if (list.childElementCount) holds.append(list);
    for (const effect of detail.unresolved) {
      holds.append(button(`Execution unconfirmed · ${effect.run_id.slice(0, 8)} · ${effect.id}`,
        () => openRun(effect.run_id, "agents", "", effect.process_id)));
      if (effect.recovery_config) {
        const quote = value => "'" + value.replaceAll("'", "'\"'\"'") + "'";
        const inference = effect.recovery_kind === "inference";
        const args = `${quote(effect.recovery_config)} ${quote(effect.id)}`;
        const command = inference
          ? `polyinference reconcile ${args} --confirm-stopped --evidence /path/to/evidence.txt`
          : `polyinference search reconcile ${args}`;
        const instructions = inference
          ? "Stop the workspace. Verify that the provider and host work have ended. Replace the evidence path with a file documenting that verification, then run the command and restart the workspace."
          : "Stop the workspace server before reconciling this Search operation.";
        holds.append(node("p", instructions, "observation"),
          node("pre", command, "recovery-command"),
          button("Copy recovery command", () => navigator.clipboard.writeText(command)));
        if (effect.queued_followers?.length) {
          const followers = node("ul");
          for (const id of effect.queued_followers) {
            const item = node("li");
            const title = state.index?.runs.find(run => run.id === id)?.title || id;
            item.append(button(`Queued · ${title}`, () => openRun(id, "agents")));
            followers.append(item);
          }
          holds.append(followers);
        }
      }
    }
    if (detail.holds.length || detail.unresolved.length) holds.append(recordPanel("Hold and operation references",
      {holds: detail.holds, unresolved: detail.unresolved}));
    content.push(holds);
  }
  replaceReport(surface, state.root, content);
}

function statusBadge(process) {
  const glyphs = {running: "●", waiting: "◷", finished: "■", preempted: "Ⅱ"};
  const badge = node("span", null, `status ${process.category}`);
  const icon = glyphs[process.category];
  if (icon) {
    const marker = node("span", icon);
    marker.setAttribute("aria-hidden", "true");
    badge.append(marker);
  }
  badge.append(process.status);
  return badge;
}

const failedAttempt = attempt => !!attempt.error_kind || ["failed", "uncertain", "cancelled"].includes(attempt.state);
const problem = process => process.unconfirmed || ["Paused", "Interrupted"].includes(process.status)
  || /failed|cancelled/i.test(process.reason) || process.attempts.some(failedAttempt);

let summaryKey = "";
function retryHistory(attempts) {
  const retries = attempts.filter(attempt => attempt.retry_kind);
  if (!retries.length) return null;
  const records = new Map(attempts.map(attempt => [attempt.id, attempt]));
  const history = node("ol", null, "timeline");
  for (const retry of retries) {
    const previous = records.get(retry.retry_of);
    const limit = previous?.output_limit;
    const cause = retry.retry_kind === "output"
      ? `The model reached ${limit ? "the " + number(limit) + "-token limit" : "its output limit"}.`
      : `The earlier attempt failed${previous?.error_kind ? " (" + previous.error_kind + ")" : ""}.`;
    const action = retry.retry_kind === "output"
      ? "Requested a shorter response under the same limit." : "Retried the same request.";
    const item = node("li");
    item.append(node("strong", `${date(retry.at)} · ${retry.model || "Model"} · ${retry.state}`),
      node("p", cause + " " + action));
    history.append(item);
  }
  return folded(`Automatic retries · ${retries.length}`, history);
}

function renderOutcome(detail) {
  const area = $("run-summary");
  const turn = state.turn;
  const key = JSON.stringify([state.root, state.run, detail && {...detail, captured_at: null}, turn?.status, turn?.error]);
  if (key === summaryKey) return;
  summaryKey = key;
  if (!detail) {
    area.replaceChildren();
    return;
  }
  const status = turn?.status || detail.status;
  const issues = detail.processes.filter(problem);
  const attempts = detail.processes.flatMap(p => p.attempts);
  const codes = [...new Set(attempts.map(a => a.error_kind).filter(Boolean))];
  const failed = needsReview({status});
  area.classList.toggle("alert", failed);
  const outcome = heading(`Request ${status}` + (turn?.agent ? " · " + capital(turn.agent) : ""));
  const items = [outcome];
  if (turn?.text) items.push(node("p", turn.text.slice(0, 180) + (turn.text.length > 180 ? "…" : ""), "summary-prompt"));
  const reason = turn?.error || detail.reason;
  if (detail.inspectionError) items.push(node("p", "Process details unavailable. " + detail.inspectionError, "form-error"));
  if (detail.chatError) items.push(node("p", "The submitted prompt could not be loaded. " + detail.chatError, "form-error"));
  const referral = "The agent could not finish. Check Agent Monitoring for details.";
  if (reason && reason !== referral) items.push(node("p", reason, "form-error"));
  const retries = retryHistory(attempts);
  if (retries) {
    if (status === "completed" && attempts.some(a => a.retry_kind && a.state === "succeeded")) {
      items.push(node("p", "Recovered automatically. Review the answer before using it.", "observation"));
    }
    items.push(retries);
  }
  if (codes.length) items.push(node("p", "Recorded operation errors · " + codes.join(", "),
    failed ? "form-error" : "observation"));
  if (failed && !issues.length && !detail.inspectionError) {
    const successes = attempts.filter(attempt => attempt.state === "succeeded").length;
    items.push(node("p", (successes && successes === attempts.length
      ? `All ${successes} recorded operations succeeded. The agent still did not return a completed answer. `
      : "No failing operation was reported. ") +
      (!reason || reason === referral ? "No further cause is available in these records." : ""), "observation"));
  }
  const lookups = detail.processes.filter(p => p.step?.startsWith("lookup-"));
  if (failed && turn?.agent === "simple" && !turn.public_search && !turn.documents.length && lookups.length) {
    items.push(node("p", `${lookups.length} document lookup${lookups.length === 1 ? "" : "s"} ran with no attached files. ${turn.included_run
      ? "Only the last exchange was included." : "No previous messages were included."} Try adding the missing facts directly.`, "diagnosis"));
  }
  const actions = node("div", null, "reply-actions");
  actions.append(button(failed ? "Back to chat" : "View reply", () => openChat(detail.chat_id, detail.id)),
    button("View OS resources", () => selectView("os")), copyButton("Copy request ID", detail.id));
  if (issues.length) actions.append(button("Inspect first issue", () => {
    $("search").value = $("binding").value = "";
    state.filter = "issues";
    state.process = issues[0].id;
    renderProcesses();
    $("process-detail").scrollIntoView({block: "nearest"});
  }));
  items.push(actions);
  if (failed) items.push(node("p", status === "failed"
    ? "Review the input and prior exchange below. Use Edit and retry in chat to restate missing details."
    : "Check OS resource holds before retrying. The original work may still be in progress.", "observation"));
  const info = [["Request ID", detail.id], ["Conversation", detail.chat_id], ["Created", date(turn?.created_at)],
    ["Deadline", date(turn?.cutoff)], ["Finished", date(turn?.finished_at)],
    ["Processes", detail.processes.length], ["Operations", attempts.length], ["Steps to review", issues.length]];
  if (turn) info.push(["Model selection", Object.values(turn.models).map(endpointLabel).join(" / ")],
    ["Web search", turn.web_search_provider || (turn.public_search ? "Enabled" : "Off")],
    ["Documents", turn.documents.join(", ") || "None"], ["Previous exchange", turn.included_run || "None"],
    ["Confirmed model and tool calls", number(turn.completed_requests)]);
  const request = folded("Request details and context", definitions(info));
  if (turn) {
    request.append(heading("Submitted prompt", "h3"), node("p", turn.text, "message-text"));
    if (turn.included_run) request.append(button("Inspect previous exchange", () => openRun(turn.included_run, "agents")));
  }
  const timeline = node("ol", null, "timeline");
  for (const process of [...detail.processes].sort((a, b) => String(a.started_at).localeCompare(b.started_at))) {
    const step = node("li");
    step.append(node("strong", process.name), node("span", ` · ${date(process.started_at)} · ${process.reason}`));
    if (process.started_at && process.finished_at) {
      step.append(node("span", ` · ${number(new Date(process.finished_at) - new Date(process.started_at))} ms`));
    }
    for (const attempt of process.attempts) {
      step.append(node("div", [attempt.kind?.replaceAll("_", " "), attempt.state, attempt.location,
        attempt.model, attempt.error_kind].filter(Boolean).join(" · "), failedAttempt(attempt) ? "form-error" : "reply-meta"));
    }
    timeline.append(step);
  }
  items.push(request);
  if (timeline.children.length) items.push(folded("Execution timeline", timeline));
  if (!detail.inspectionError) items.push(recordPanel("Bindings, reservations and holds",
    {lanes: detail.lanes, reservations: detail.reservations, holds: detail.holds}));
  replaceReport(area, detail.id, items);
}

function revealProcess() {
  $("process-detail").focus({preventScroll: true});
  $("process-detail").scrollIntoView({block: "start"});
}

function renderInspector(process) {
  const panel = $("process-detail");
  if (!process) {
    panel.replaceChildren(heading("Process details"), node("p", "Select a process in the table."));
    return;
  }
  const items = [heading(process.name), node("p", process.id, "mono"), statusBadge(process)];
  if (process.unconfirmed) items.push(node("p", "Execution unconfirmed", "status warning"));
  items.push(folded("Timing, ownership and cleanup", definitions([
    ["Role", process.role], ["Parent", process.parent], ["Selected model", process.model],
    ["Binding", process.binding], ["Reason", process.reason], ["Started", date(process.started_at)],
    ["Finished", date(process.finished_at)], ["Cleanup", process.cleanup], ["Step", process.step],
  ])));
  if (process.wait?.since) items.push(node("p", `Waiting since ${date(process.wait.since)}`));
  if (process.wait?.targets?.length) items.push(node("p", `Waiting for ${process.wait.targets.join(", ")}`));
  if (process.reservations.length || process.permits.length) {
    items.push(node("p", `Resource references · ${[...process.reservations, ...process.permits].join(", ")}`));
  }
  items.push(heading(`Recorded operations · ${process.attempts.length}`, "h3"));
  if (!process.attempts.length) items.push(node("p", "No operation records yet."));
  for (const [index, attempt] of process.attempts.entries()) {
    const row = node("div", null, "attempt");
    row.append(node("strong", `${attempt.kind?.replaceAll("_", " ") || "Operation"} · ${attempt.state}`),
      node("p", attempt.id, "mono"), node("p", date(attempt.at)));
    if (attempt.model) row.append(node("p", `${attempt.confirmed ? "Recorded" : "Attempted"} model · ${attempt.model}`));
    if (attempt.location) row.append(node("p", `Recorded location · ${attempt.location}`));
    if (attempt.session) row.append(node("p", `Provider session · ${attempt.session}`, "mono"));
    if (attempt.error_kind) row.append(node("p", `Failure · ${attempt.error_kind}`, "form-error"));
    const label = `${index + 1} · ${attempt.kind?.replaceAll("_", " ") || "Operation"} · ${attempt.state}`;
    row.append(definitions([["Binding", attempt.binding], ["Backend confirmed", attempt.confirmed ? "Yes" : "No"]]));
    items.push(folded(label, row));
  }
  items.push(recordPanel("Process record", process), button("Back to processes", () => {
    const selected = $("process-rows").querySelector('[aria-pressed="true"]');
    selected?.focus();
    selected?.scrollIntoView({block: "center"});
  }, "return-table"));
  replaceReport(panel, process.id, items);
}

let processKey = "";
function renderProcesses() {
  const detail = state.detail;
  renderOutcome(detail);
  const search = $("search").value.trim().toLowerCase();
  const binding = $("binding").value;
  const processes = (detail?.processes || []).filter(process =>
    (!binding || process.binding === binding) &&
    (!search || [process.name, process.step, process.id, process.model, process.role, detail.title,
      process.reason, ...process.attempts.flatMap(a => [a.id, a.kind, a.error_kind, a.state])].some(
      value => value?.toLowerCase().includes(search))));
  const counts = processes.reduce((result, process) => {
    result[process.category] = (result[process.category] || 0) + 1;
    return result;
  }, {all: processes.length});
  counts.issues = processes.filter(problem).length;
  const labels = {all: "All", issues: "Step issues", running: "Running", preempted: "Preempted", waiting: "Waiting", finished: "Finished"};
  for (const item of document.querySelectorAll("[data-filter]")) {
    const key = item.dataset.filter;
    item.setAttribute("aria-pressed", String(key === state.filter));
    item.textContent = item.disabled ? labels[key] : `${labels[key]} ${counts[key] || 0}`;
  }
  for (const item of document.querySelectorAll("[data-sort]")) {
    if (item.dataset.sort === state.sort) {
      item.parentNode.setAttribute("aria-sort", state.direction === 1 ? "ascending" : "descending");
    } else item.parentNode.removeAttribute("aria-sort");
  }
  $("agents-observation").textContent = observation(detail) +
    (state.index?.scheduler_available ? "" : " · Direct mode. Scheduler preemption is unavailable.");
  const rows = processes.filter(process => state.filter === "issues" ? problem(process)
    : state.filter === "all" || state.filter === process.category);
  const order = {running: 0, waiting: 1, preempted: 2, other: 3, finished: 4};
  rows.sort((a, b) => state.sort ? state.direction * String(a[state.sort] || "").localeCompare(String(b[state.sort] || ""))
    : order[a.category] - order[b.category] || String(a.started_at || "").localeCompare(String(b.started_at || "")));
  const selected = rows.find(process => process.id === state.process) || rows.find(problem) || rows[0];
  const key = JSON.stringify([state.root, state.run, !!detail, detail?.inspectionError, rows, state.process, state.filter]);
  if (processKey === key) return;
  processKey = key;
  const focused = document.activeElement?.dataset?.process;
  const content = rows.map(process => {
    const row = node("tr", null, process === selected ? "selected" : "");
    const name = button(process.name, () => {
      state.process = process.id;
      renderProcesses();
      if (window.matchMedia("(max-width: 870px)").matches) revealProcess();
    }, "process-name");
    name.dataset.process = process.id;
    name.setAttribute("aria-pressed", String(process === selected));
    const title = node("td");
    title.append(name);
    const status = node("td");
    status.append(statusBadge(process));
    const reason = process.unconfirmed ? `${process.reason} · Execution unconfirmed` : process.reason;
    const error = process.attempts.find(attempt => attempt.error_kind)?.error_kind;
    row.append(title, node("td", capital(process.binding) || "—"), status,
      node("td", date(process.started_at), "mono"), node("td", error || reason, problem(process) ? "form-error" : ""));
    return row;
  });
  $("process-rows").replaceChildren(...content);
  if (focused) Array.from($("process-rows").querySelectorAll("button")).find(
    item => item.dataset.process === focused)?.focus({preventScroll: true});
  const empty = $("process-empty");
  empty.hidden = Boolean(rows.length);
  empty.textContent = detail?.inspectionError ? "Process records could not be loaded." :
    detail?.processes.length ? "No processes match these filters."
    : detail ? "No processes have been recorded." : state.run ? "Loading invocation…" : "No invocations yet.";
  renderInspector(selected);
  if (selected?.id === state.process && document.activeElement === $("agents-title")) revealProcess();
}

function render() {
  renderSidebar();
  renderRunChoices();
  if (state.view === "chat") {
    renderChat();
    updateComposer();
  } else if (state.view === "os") renderOS();
  else renderAgents();
}

async function refresh() {
  if (state.polling) return;
  state.polling = true;
  const generation = state.generation;
  try {
    const index = await api();
    if (generation !== state.generation) return;
    if (state.root !== index.state_root_id) loadRoot(index.state_root_id);
    if (state.olderRuns.length && state.index) {
      const current = new Set(index.runs.map(row => row.id));
      const seen = new Set(state.olderRuns.map(row => row.id));
      state.olderRuns.push(...state.index.runs.filter(row => !current.has(row.id) && !seen.has(row.id)));
    }
    const changed = JSON.stringify(index.agents) !== JSON.stringify(state.index?.agents);
    if (!changed) index.agents = state.index.agents;
    state.index = index;
    if (changed) renderComposer();
    renderRunChoices();
    if (state.view === "chat" && currentChat()) {
      const rows = await api("/chat?id=" + encodeURIComponent(currentChat()));
      if (generation !== state.generation) return;
      state.rows = rows;
    }
    if (state.view === "os") {
      const observation = await api("/os");
      if (generation !== state.generation) return;
      state.os = observation;
    } else {
      const id = state.view === "chat"
        ? chatSummary()?.active_invocation_id : state.run;
      let detail = null;
      if (id) {
        try { detail = await api("/invocation?id=" + encodeURIComponent(id)); }
        catch (error) {
          const run = [...index.runs, ...state.olderRuns].find(candidate => candidate.id === id);
          if (!run || error.code === "state_root_changed") throw error;
          detail = {...run, processes: [], inspectionError: error.message};
        }
      }
      if (generation !== state.generation) return;
      if (state.view === "agents" && detail && (state.turn?.id !== id || state.turn?.status !== detail.status)) {
        try {
          const rows = await api("/chat?id=" + encodeURIComponent(detail.chat_id));
          if (generation !== state.generation) return;
          state.turn = rows.find(row => row.id === id);
        } catch (error) {
          if (generation !== state.generation) return;
          if (error.code === "state_root_changed") throw error;
          detail.chatError = error.message;
          state.turn = null;
        }
      }
      state.detail = detail;
    }
    if (state.view === "os" || (state.view === "agents" && state.run)) {
      await scheduler?.monitor(generation);
      if (generation !== state.generation) return;
      if (state.view === "os") $("os-data").hidden = false;
    }
    $("connection").textContent = index.host_error ? "Workspace unavailable" : "Connected";
    $("connection").classList.toggle("ready", !index.host_error);
    $("chat-list").removeAttribute("data-stale");
    const blocked = index.dispatch_blocked && state.view !== "os"
      ? "New turns are paused across chats. Open OS Monitoring → Resource holds to review unresolved work." : "";
    const unavailable = new Set(index.agents.flatMap(item => item.fields.flatMap(field =>
      field.options.map(model => model.disabled_reason).filter(Boolean))));
    const hostError = index.host_error ? [index.host_error, ...unavailable].join(" ") : "";
    fieldMessage("app-error", hostError || (otherPending() ?
      "Pending message belongs to another workspace. Reopen the original workspace to confirm." : blocked));
    render();
  } catch (error) {
    if (generation !== state.generation) return;
    $("connection").classList.remove("ready");
    $("connection").textContent = "Connection interrupted";
    $("chat-list").setAttribute("data-stale", "");
    fieldMessage("app-error", `Could not refresh the workspace. ${error.message}`);
  } finally {
    state.polling = false;
    if (generation !== state.generation) void refresh();
  }
}

for (const item of document.querySelectorAll("[data-view]")) {
  item.addEventListener("click", () => {
    if (item.dataset.view === "agents") return showAgents();
    if (state.view !== item.dataset.view) {
      state.detail = null;
      selectView(item.dataset.view);
    }
  });
}
$("all-agents").addEventListener("click", showAgents);
$("more-waiting").addEventListener("click", () => selectView("os"));
$("inspect-run").addEventListener("click", () => openRun($("agents-run").value, "agents"));
$("agents-run").addEventListener("change", event => openRun(event.target.value, "agents"));
$("older-runs").addEventListener("click", async () => {
  const before = state.olderRuns.length ? state.runBefore : state.index?.before;
  if (!before) return;
  const root = state.root;
  $("older-runs").disabled = true;
  try {
    const page = await api("/runs?before=" + encodeURIComponent(before));
    if (state.root !== root) return;
    state.olderRuns = [...new Map([...state.olderRuns, ...state.index.runs, ...page.runs].map(row => [row.id, row])).values()];
    state.runBefore = page.before;
    renderRunChoices();
  } catch (error) {
    fieldMessage("app-error", error.message);
  } finally {
    $("older-runs").disabled = false;
  }
});
for (const item of document.querySelectorAll("[data-filter]")) {
  item.addEventListener("click", () => { state.filter = item.dataset.filter; renderProcesses(); });
}
for (const item of document.querySelectorAll("[data-sort]")) {
  item.addEventListener("click", () => {
    state.direction = state.sort === item.dataset.sort ? -state.direction : 1;
    state.sort = item.dataset.sort;
    renderProcesses();
  });
}
$("search").addEventListener("input", renderProcesses);
$("binding").addEventListener("change", renderProcesses);
$("new-chat").addEventListener("click", () => openChat(newDraftKey()));
$("agent").addEventListener("change", event => {
  const active = draft();
  active.preferences[active.agent] = {models: {...active.models}, workspace: active.workspace};
  active.agent = event.target.value;
  const saved = active.preferences[active.agent] || state.defaults.preferences?.[active.agent];
  active.models = {...saved?.models};
  active.workspace = saved?.workspace || "";
  renderComposer();
  rememberChoice();
});
$("message").addEventListener("input", event => {
  const active = draft();
  active.text = event.target.value;
  active.error = active.notice = "";
  saveDrafts();
  updateComposer();
  renderSidebar();
});
$("workspace-input").addEventListener("change", event => {
  draft().workspace = event.target.value;
  if (draft().workspace && draft().publicSearch) {
    draft().publicSearch = false;
    draft().notice = "Public search was cleared for this workspace.";
  }
  rememberChoice();
});
$("include-previous").addEventListener("change", event => {
  draft().previous = event.target.checked;
  draft().previousId = draft().previous ? chatSummary()?.tail_invocation_id : null;
  draft().previousRevision = draft().previous ? scheduler?.tailRevision() : null;
  if (draft().previous) draft().publicSearch = false;
  rememberChoice();
});
$("public-search").addEventListener("change", event => {
  draft().publicSearch = event.target.checked;
  if (draft().publicSearch) {
    draft().previous = false;
    draft().previousId = draft().previousRevision = draft().previousOccurrence = null;
  }
  rememberChoice();
});
$("mode").addEventListener("click", () => $("more-toggle").click());
const bytes = text => new TextEncoder().encode(text).length;
const documentBytes = documents => Object.values(documents).reduce((size, text) => size + bytes(text), 0);
const imageHeader = "Image attachment · ";
const imageURL = text => text.startsWith(imageHeader) && text.match(/\n(data:image\/jpeg;base64,[A-Za-z0-9+/=]+)$/)?.[1];

function previewFile(name, text) {
  const url = imageURL(text);
  $("preview-name").textContent = name;
  $("preview-image").hidden = !url;
  if (url) $("preview-image").src = url;
  else $("preview-image").removeAttribute("src");
  $("preview-note").textContent = url
    ? "The agent can look up a text document with image details, a brightness map and this JPEG preview. Native vision is unavailable."
    : "The agent can look up excerpts of this document.";
  $("preview-text").textContent = url ? text.slice(0, -url.length) : text;
  $("preview").showModal();
}
$("close-preview").onclick = () => $("preview").close();
$("preview").addEventListener("close", () => {
  $("preview-image").removeAttribute("src");
  $("preview-text").textContent = "";
});

function renderFiles(active, names, locked) {
  const frozen = locked || !!active.readingFiles;
  const container = $("files-summary");
  if (container.documents === active.documents && container.frozen === frozen && container.issue === active.fileError) return;
  container.documents = active.documents;
  container.frozen = frozen;
  container.issue = active.fileError;
  let images = 0;
  container.replaceChildren(...names.map(name => {
    const text = active.documents[name];
    const url = imageURL(text);
    const chip = node("div", null, "attachment-chip");
    const preview = button(null, () => previewFile(name, text));
    preview.title = "Preview " + name;
    preview.setAttribute("aria-label", preview.title);
    if (url) {
      images++;
      const thumb = node("img");
      thumb.alt = "";
      thumb.src = url;
      preview.append(thumb);
    }
    preview.append(node("span", name));
    const remove = button("×", () => {
      const next = {...active.documents};
      delete next[name];
      active.documents = next;
      active.fileError = "";
      filesChanged();
      (container.querySelector("button") || $("attach")).focus();
    });
    remove.setAttribute("aria-label", "Remove " + name);
    remove.disabled = frozen;
    chip.append(preview, remove);
    return chip;
  }));
  container.hidden = !names.length;
  $("file-caption").hidden = !names.length && !active.fileError;
  $("file-total").textContent = names.length
    ? `${names.length} / 64 files · ${number(documentBytes(active.documents))} / 128,000 bytes${images ? " · Images sent as text with JPEG previews" : ""}`
    : "No files added";
  $("clear-files").textContent = names.length ? "Clear all" : "Dismiss";
}

function filesChanged() {
  saveDrafts();
  updateComposer();
  renderSidebar();
}

// The workspace accepts UTF-8 documents only. Keep a real, bounded thumbnail
// with a human-readable representation at the start of the first excerpt.
async function imageDocument(file, name) {
  if (file.size > 20_000_000) throw new Error(name + " exceeds the 20 MB image input limit.");
  const bitmap = await createImageBitmap(file);
  try {
    const {width, height} = bitmap;
    const canvas = node("canvas");
    const ctx = canvas.getContext("2d", {willReadFrequently: true});
    function draw(scale) {
      canvas.width = Math.max(1, Math.round(width * scale));
      canvas.height = Math.max(1, Math.round(height * scale));
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    }
    draw(Math.min(32 / width, 24 / height, 1));
    const colors = new Map();
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    let grid = "";
    for (let i = 0; i < pixels.length; i += 4) {
      const r = pixels[i], g = pixels[i + 1], b = pixels[i + 2];
      const color = "#" + [r, g, b].map(c => c.toString(16).padStart(2, "0")).join("");
      colors.set(color, (colors.get(color) || 0) + 1);
      if (i % (4 * canvas.width) === 0) grid += "\n";
      grid += "@%#*+=-:. "[Math.round((r * .299 + g * .587 + b * .114) * 9 / 255)];
    }
    const palette = [...colors].sort((a, b) => b[1] - a[1]).slice(0, 6).map(([color]) => color).join(", ");
    const info = imageHeader + name + " · " + width + " × " + height +
      "\nSampled colors: " + palette + "\nBrightness map (dark to light):" + grid;
    for (const side of [768, 512, 320, 192]) {
      draw(Math.min(1, side / Math.max(width, height)));
      const result = info + "\nJPEG thumbnail:\n" + canvas.toDataURL("image/jpeg", .78);
      if (bytes(result) <= 64000) return result;
    }
    throw new Error("Preview too large.");
  } finally { bitmap.close(); }
}

function selectedFiles(list) {
  return [...list].map(file => ({file, name: file.webkitRelativePath || file.name}));
}

// Read entries synchronously during drop, before the browser protects the data store.
function droppedFiles(transfer) {
  const items = [...(transfer.items || [])].filter(item => item.kind === "file");
  if (!items.length) return selectedFiles(transfer.files);
  return items.map(item => {
    const entry = item.webkitGetAsEntry?.();
    if (entry) return {entry, name: entry.name};
    const file = item.getAsFile();
    return {file, name: file?.name || "Dropped item"};
  });
}

async function collectFiles(sources) {
  const files = [];
  let skipped = 0, visited = 0;
  async function walk({entry, file, name}) {
    if (++visited > 1024) throw new Error("Choose a smaller folder.");
    if (name.split("/").some(part => part.startsWith(".") || part === "node_modules")) {
      skipped++;
      return;
    }
    if (Array.from(name).length > 128) throw new Error("File paths must fit in 128 characters. Choose a subfolder.");
    if (entry?.isDirectory) {
      const reader = entry.createReader();
      while (true) {
        const batch = await new Promise((resolve, reject) => reader.readEntries(resolve, reject));
        if (!batch.length) break;
        for (const child of batch) await walk({entry: child, name: name + "/" + child.name});
      }
    } else {
      if (files.length >= 64) throw new Error("Choose up to 64 documents.");
      if (entry) file = await new Promise((resolve, reject) => entry.file(resolve, reject));
      if (!file) throw new Error("Cannot read " + name + ". Try Attach folder under Options.");
      files.push({file, name});
    }
  }
  for (const source of sources) await walk(source);
  if (!files.length) throw new Error("No readable files. Hidden items and node_modules are excluded.");
  return {files, skipped};
}

async function attachSources(sources) {
  const active = draft();
  if (active.pending || active.sending || active.readingFiles || !sources.length) return;
  active.readingFiles = true;
  active.notice = active.error = active.fileError = "";
  updateComposer();
  try {
    const {files, skipped} = await collectFiles(sources);
    const next = new Map(Object.entries(active.documents));
    const incoming = new Set();
    let total = documentBytes(active.documents);
    let replaced = false;
    for (const {name, file} of files) {
      if (incoming.has(name)) throw new Error("Duplicate path " + name + ". Choose distinct files.");
      incoming.add(name);
      if (next.has(name)) {
        total -= bytes(next.get(name));
        replaced = true;
      } else if (next.size >= 64) throw new Error("Choose up to 64 documents.");
      let text;
      if (/^image\/(png|jpeg|webp|gif|avif|bmp)$/i.test(file.type) || /\.(png|jpe?g|webp|gif|avif|bmp)$/i.test(name)) {
        try { text = await imageDocument(file, name); }
        catch { throw new Error("Cannot preview " + name + ". Choose a valid raster image up to 20 MB."); }
      } else {
        if (file.size > 128000) throw new Error(name + " exceeds the 128 KB text limit.");
        try {
          text = new TextDecoder("utf-8", {fatal: true}).decode(await file.arrayBuffer());
          if (text.includes("\0") || /^%PDF-/.test(text)) throw new Error();
        } catch { throw new Error("Cannot read " + name + ". Choose UTF-8 text or raster images."); }
      }
      total += bytes(text);
      if (total > 128000) throw new Error("Attachments exceed 128 KB in total. Choose fewer files.");
      next.set(name, text);
    }
    active.documents = Object.fromEntries(next);
    active.notice = [skipped ? "Skipped hidden items or node_modules." : "", replaced ? "Replaced matching files." : ""].filter(Boolean).join(" ");
  } catch (error) {
    active.fileError = error.message + (Object.keys(active.documents).length
      ? " Existing files unchanged. Clear or reselect before sending." : "");
  } finally {
    active.readingFiles = false;
    if (active === draft()) filesChanged();
    else saveDrafts();
  }
}

$("attach").addEventListener("click", () => $("files").click());
$("attach-folder").addEventListener("click", () => {
  closePopovers();
  $("folder").click();
});
$("clear-files").addEventListener("click", () => {
  draft().documents = {};
  draft().fileError = draft().notice = "";
  filesChanged();
});
for (const input of [$("files"), $("folder")]) input.addEventListener("change", () => {
  const files = selectedFiles(input.files);
  input.value = "";
  void attachSources(files);
});
for (const type of ["dragenter", "dragover", "drop"]) document.addEventListener(type, event => {
  if (!event.dataTransfer.types.includes("Files")) return;
  event.preventDefault();
  const inside = $("conversation").contains(event.target) && state.view === "chat";
  const allowed = inside && state.root && !$("attach").disabled;
  event.dataTransfer.dropEffect = allowed ? "copy" : "none";
  $("drop-target").hidden = !allowed || type === "drop";
  if (allowed && type === "drop") {
    closePopovers();
    void attachSources(droppedFiles(event.dataTransfer));
  }
});
document.addEventListener("dragleave", event => {
  if (!$("conversation").contains(event.relatedTarget)) $("drop-target").hidden = true;
});
$("message").addEventListener("paste", event => {
  if (!event.clipboardData.files.length) return;
  event.preventDefault();
  void attachSources(selectedFiles(event.clipboardData.files));
});

const pendingPrefix = "polyinference:pending:";

function storedPending() {
  try {
    return Object.keys(sessionStorage).filter(key => key.startsWith(pendingPrefix)).flatMap(key => {
      try { return [JSON.parse(sessionStorage.getItem(key))]; }
      catch { return []; }
    });
  } catch { return []; }
}

function otherPending() {
  return storedPending().some(entry => entry?.body?.state_root_id !== state.root);
}

function loadRoot(root) {
  scheduler?.reset();
  if (state.root) state.workspaces.set(state.root, {drafts: state.drafts, chat: state.chat, defaults: state.defaults});
  const saved = state.workspaces.get(root);
  state.root = root;
  state.drafts = saved?.drafts || new Map();
  state.chat = saved?.chat || newDraftKey();
  state.rows = [];
  state.positions.clear();
  state.turn = state.detail = null;
  state.defaults = saved?.defaults || {};
  state.viewedChat = state.transcriptKey = state.chatsKey = "";
  state.storageFailed = false;
  $("chat-query").value = "";
  $("preview").close();
  state.os = null;
  state.run = "";
  state.olderRuns = [];
  state.runBefore = null;
  state.reply = "";
  state.index = null;
  closePopovers();
  if (root && !saved) {
    try {
      const savedTab = JSON.parse(sessionStorage.getItem("polyinference:drafts:" + root));
      if (savedTab) {
        state.chat = savedTab.chat;
        state.defaults = savedTab.defaults;
        for (const [id, value] of savedTab.entries) state.drafts.set(id, {...freshDraft(), ...value});
      }
    } catch { /* Pending submissions must still be recovered if draft storage fails. */ }
    for (const envelope of storedPending()) {
      const body = envelope?.body;
      if (body?.state_root_id !== root) continue;
      const key = body.chat_id || envelope.key;
      // The receipt records what was sent. A paused choice can still be on for the next prompt.
      const savedChoice = state.drafts.get(key);
      state.drafts.set(key, {...freshDraft(), text: body.text, agent: body.agent, models: body.models,
        documents: body.documents || {}, previous: savedChoice?.previous ?? body.include_previous,
        publicSearch: savedChoice?.publicSearch ?? Boolean(body.public_search), preferences: savedChoice?.preferences || {},
        workspace: body.workspace_ref || "", previousId: body.expected_tail_id,
        previousRevision: body.expected_tail_revision, previousOccurrence: body.scheduling?.included_occurrence,
        scheduling: body.scheduling, pending: envelope});
      state.chat = key;
    }
  }
}

function canonicalJSON(value) {
  if (typeof value !== "object" || value === null) return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(canonicalJSON).join(",") + "]";
  const keys = Object.keys(value).sort((left, right) => {
    const a = Array.from(left, char => char.codePointAt(0));
    const b = Array.from(right, char => char.codePointAt(0));
    for (let i = 0; i < Math.min(a.length, b.length); i++) if (a[i] !== b[i]) return a[i] - b[i];
    return a.length - b.length;
  });
  return "{" + keys.map(key => JSON.stringify(key) + ":" + canonicalJSON(value[key])).join(",") + "}";
}

async function fingerprint(body) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonicalJSON(body)));
  return "sha256:" + Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("");
}

function submission(action) {
  const active = draft();
  const context = chatSummary();
  const managed = state.index?.scheduler_available;
  const {previous, web} = modeFor(active);
  return {
    api_version: 2, state_root_id: state.root, action, id: crypto.randomUUID().replaceAll("-", ""),
    chat_id: currentChat(), text: active.text, agent: active.agent, models: {...active.models},
    ...(web ? {public_search: true} : {documents: {...active.documents}}),
    include_previous: previous,
    ...(previous ? {expected_tail_id: managed ? active.previousId : context?.tail_invocation_id || null} : {}),
    ...(action === "send" ? {expected_admission_revision: context?.admission_revision || 0}
      : {target_invocation_id: managed ? context?.active_invocation_id || null : queueTarget(context)}),
    ...(active.workspace ? {workspace_ref: active.workspace} : {}),
    ...scheduler?.preferences(),
  };
}

async function submit(action) {
  const sourceKey = state.chat;
  const sourceRoot = state.root;
  const drafts = state.drafts;
  const active = draft();
  const confirming = Boolean(active.pending);
  const selected = () => state.root === sourceRoot && state.chat === sourceKey;
  if (action === "steer" && !state.index.scheduler_available &&
      !window.confirm("Direct mode may queue a new billable turn if steering fails. Allow this fallback?")) return;
  const body = active.pending?.body || submission(action);
  const storageKey = pendingPrefix + sourceRoot + ":" + body.id;
  active.sending = true;
  active.error = "";
  updateComposer();
  try {
    const envelope = active.pending || {body, key: sourceKey, fingerprint: await fingerprint(body)};
    active.pending = envelope;
    if (selected()) updateComposer();
    if (state.root === sourceRoot) saveDrafts();
    try { sessionStorage.setItem(storageKey, JSON.stringify(envelope)); }
    catch { active.notice = "Pending message " + body.id + " is retained in this open tab."; }
    const index = await api();
    if (index.state_root_id !== sourceRoot) return;
    const ack = confirming ? await api("/confirm", {state_root_id: sourceRoot, id: body.id, fingerprint: envelope.fingerprint})
      : await api("/send", body);
    if (ack.state_root_id !== sourceRoot) return;
    try { sessionStorage.removeItem(storageKey); } catch { /* The receipt remains available. */ }
    active.pending = null;
    if (ack.disposition === "not_accepted") {
      active.notice = "The message was not accepted. Send the restored draft when ready.";
      return;
    }
    if (drafts.get(sourceKey) === active) {
      drafts.delete(sourceKey);
      if (!drafts.has(ack.chat_id)) drafts.set(ack.chat_id, {...freshDraft(), ...settings(active, true, Boolean(body.scheduling))});
    }
    const showReceipt = selected();
    if (showReceipt) {
      openChat(ack.chat_id, ack.invocation_id || ack.id);
      $("message").focus();
    }
    scheduler?.accepted(active, ack, showReceipt);
  } catch (error) {
    if (error.rejected && !confirming && error.code !== "state_root_changed") {
      active.pending = null;
      try { sessionStorage.removeItem(storageKey); } catch { /* In-memory draft remains. */ }
    }
    active.error = error.message;
  } finally {
    active.sending = false;
    if (state.root === sourceRoot) saveDrafts();
    updateComposer();
    void refresh();
  }
}

$("composer").addEventListener("submit", event => {
  event.preventDefault();
  if (!$("send").disabled) void submit($("send").dataset.action);
});
$("queue").addEventListener("click", () => { if (!$("queue").disabled) void submit("queue"); });
$("message").addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey && !event.altKey && !event.isComposing && event.keyCode !== 229) {
    event.preventDefault();
    $("composer").requestSubmit($("send"));
  }
});

const popovers = [["more-toggle", "more-options"], ["models-toggle", "models"]];
function closePopovers(returnFocus = false) {
  for (const [trigger, panel] of popovers) {
    if ($(panel).hidden) continue;
    $(panel).hidden = true;
    $(trigger).setAttribute("aria-expanded", "false");
    if (returnFocus) $(trigger).focus();
  }
}
for (const [trigger, panel] of popovers) {
  $(trigger).addEventListener("click", () => {
    const open = $(panel).hidden;
    closePopovers();
    if (!open) return;
    $(panel).hidden = false;
    $(trigger).setAttribute("aria-expanded", "true");
    $(panel).querySelector("select:not(:disabled), label:not([hidden]) input:not(:disabled), button:not([hidden])")?.focus();
  });
}
document.addEventListener("pointerdown", event => {
  if (event.target.id !== "mode" && !popovers.some(([trigger, panel]) => $(trigger).contains(event.target) || $(panel).contains(event.target))) closePopovers();
  if (!$("chat-sidebar").contains(event.target) && !$("toggle-chats").contains(event.target)) setChats(false);
});
document.addEventListener("focusin", event => {
  const open = popovers.find(([, panel]) => !$(panel).hidden);
  if (event.target.id !== "mode" && open && !open.some(id => $(id).contains(event.target))) closePopovers();
  if ($("chat-sidebar").hasAttribute("data-open") && !$("chat-sidebar").contains(event.target)
    && event.target !== $("toggle-chats")) setChats(false);
});
document.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  closePopovers(true);
  if ($("chat-sidebar").hasAttribute("data-open")) {
    setChats(false);
    $("toggle-chats").focus();
  }
});
function setChats(open) {
  $("chat-sidebar").toggleAttribute("data-open", open);
  $("toggle-chats").setAttribute("aria-expanded", String(open));
}
$("toggle-chats").addEventListener("click", () => {
  const open = !$("chat-sidebar").hasAttribute("data-open");
  setChats(open);
  if (open) $("new-chat").focus();
});
function resizeMessage() {
  const message = $("message");
  const compact = window.visualViewport?.height < 480 || window.innerHeight < 480;
  message.rows = compact ? 1 : 2;
  message.style.height = "auto";
  message.style.height = message.scrollHeight + "px";
}
function fitViewport() {
  const height = window.visualViewport?.height || window.innerHeight;
  document.documentElement.style.setProperty("--visible-height", Math.floor(height) + "px");
  document.body.toggleAttribute("data-keyboard", window.innerHeight - height > 110);
  document.body.toggleAttribute("data-short", height < 340);
  resizeMessage();
}
window.visualViewport?.addEventListener("resize", fitViewport);
window.addEventListener("resize", fitViewport);
fitViewport();

void refresh();
setInterval(() => { if (!document.hidden) void refresh(); }, 1600);
document.addEventListener("visibilitychange", () => { if (!document.hidden) void refresh(); });
