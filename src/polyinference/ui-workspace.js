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
  workspace: "", pending: null, sending: false, notice: "", error: ""});
const newDraftKey = () => "draft:" + crypto.randomUUID();
const state = {
  index: null, root: null, view: "chat", chat: newDraftKey(), reply: "", run: "", rows: [], detail: null,
  os: null, process: "", filter: "all", sort: "", direction: 1, generation: 0, polling: false,
  workspaces: new Map(), drafts: new Map(), olderRuns: [], runBefore: null,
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
  if (!state.drafts.has(state.chat)) state.drafts.set(state.chat, freshDraft());
  return state.drafts.get(state.chat);
}

function agent() {
  return state.index?.agents.find(item => item.id === draft().agent);
}

function modelChoices() {
  return (agent()?.fields || []).map(field =>
    field.options.find(model => model.id === draft().models[field.role] && !model.disabled_reason));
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
      updateComposer();
    });
    label.append(select);
    $("models").append(label);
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
  const target = context?.active_invocation_id;
  const contextAvailable = ["queued", "claimed", "running", "completed"].includes(context?.tail_status);
  const pending = Boolean(active.pending || active.sending);
  const restriction = pending ? "" : directRestriction(context, active);
  const mode = item?.workspace_input || "none";
  const ready = !restriction && state.root && item && !item.disabled_reason && choices.every(Boolean)
    && (mode !== "required" || active.workspace) && !active.readingFiles && !active.fileError;
  $("message").readOnly = pending;
  $("agent").disabled = pending || !state.index;
  for (const select of $("models").querySelectorAll("select")) {
    select.disabled = pending || !Array.from(select.options).some(entry => !entry.disabled && entry.value);
  }
  $("attach").disabled = pending;
  $("workspace-input").disabled = pending || mode === "none";
  $("clear-files").disabled = pending;
  $("include-previous").disabled = pending;
  const canSearch = item?.public_search && !files.length && !active.previous;
  if (!canSearch && active.publicSearch) {
    active.publicSearch = false;
    active.notice = "Public web search was cleared for this draft.";
  }
  $("search-option").hidden = !canSearch;
  $("public-search").checked = active.publicSearch;
  $("public-search").disabled = pending;
  $("context-option").hidden = !contextAvailable && !active.previous;
  const fileKey = JSON.stringify([files, pending, state.chat]);
  if ($("files-summary").dataset.key !== fileKey) {
    $("files-summary").dataset.key = fileKey;
    $("files-summary").replaceChildren(...files.map(name => {
      const chip = node("div", null, "attachment-chip");
      const remove = button("×", () => {
        delete active.documents[name];
        if (!Object.keys(active.documents).length) active.fileError = "";
        updateComposer();
        (Array.from($("files-summary").querySelectorAll("button"))[0] || $("attach")).focus();
      });
      remove.setAttribute("aria-label", `Remove ${name}`);
      remove.disabled = pending;
      chip.title = name;
      chip.append(node("span", name), remove);
      return chip;
    }));
  }
  $("files-summary").hidden = !files.length;
  $("clear-files").hidden = !files.length;
  $("queue").hidden = !target || pending;
  $("queue").disabled = !ready || !active.text.trim() || active.sending;
  $("send").disabled = active.sending || (!pending && (!ready || !active.text.trim()));
  const action = pending ? "confirm" : target ? (scheduler?.activeAction() || "steer") : "send";
  $("send").dataset.action = action;
  const label = active.sending ? "Sending…" : {confirm: "Confirm send", steer: "Steer", queue: "Queue", send: "Send"}[action];
  $("send").setAttribute("aria-label", label);
  $("send").title = label;
  $("send").textContent = action === "send" ? "↑" : label;
  const modelLabel = choices.map(model => model?.model).filter(Boolean).join(" / ");
  $("models-toggle").textContent = modelLabel || (choices.length > 1 ? "Models" : "Model");
  $("models-toggle").title = modelLabel ? `Models · ${modelLabel}` : "Choose model";
  $("models-toggle").setAttribute("aria-label", $("models-toggle").title);
  $("models-toggle").disabled = pending || !item;
  const locations = [...new Set(choices.filter(Boolean).map(model => capital(model.location)))];
  $("destination").textContent = locations.length
    ? `${files.length ? "Prompts and selected document excerpts" : "Prompts"} · ${locations.join(" + ")} inference`
    : item?.description || "";
  const missing = item?.fields.find((_, index) => !choices[index]);
  const reason = item?.disabled_reason || (missing && (
    missing.options[0]?.disabled_reason || `Choose a compatible model for ${missing.label.toLowerCase()}.`));
  const waiting = context?.queued_count && !target && !state.index?.dispatch_blocked
    ? "Waiting for capacity or an earlier turn." : "";
  fieldMessage("send-status", pending && !active.sending
    ? "Confirm send checks the saved receipt." : restriction || active.notice || reason || waiting || "");
  fieldMessage("send-error", active.fileError || active.error);
  scheduler?.composer(pending);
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
  const key = JSON.stringify([state.chat, chats, localDrafts.map(([id, value]) => [id, Boolean(value.pending)])]);
  if (state.chatsKey === key) return;
  state.chatsKey = key;
  const list = $("chat-list");
  const current = new Map([...list.children].map(item => [item.dataset.chat, item]));
  const summaries = [...chats, ...localDrafts.map(([id, value]) => ({
    id, title: value.pending ? "Pending message" : "Unsent draft", status: value.pending ? "queued" : "draft",
  }))];
  const items = summaries.map(chat => {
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
    item.querySelector(".chat-name").textContent = chat.title;
    item.style.setProperty("--agent-color", runningAgent?.color || "var(--accent)");
    item.firstChild.textContent = ["queued", "claimed"].includes(chat.status) ? "◷" : chat.status === "reconciliation" ? "!" : "";
    item.lastChild.textContent = number(chat.completed_requests);
    item.title = [chat.title, status, runningAgent?.name, `${item.lastChild.textContent} completed requests`,
      chat.reason, chat.partial_progress ? "Older activity partially observed" : null].filter(Boolean).join(" · ");
    item.setAttribute("aria-label", item.title);
    scheduler?.sidebar(item, chat);
    if (chat.id === state.chat) item.setAttribute("aria-current", "true");
    else item.removeAttribute("aria-current");
    return item;
  });
  if (!items.length) items.push(node("p", "No conversations yet.", "empty-table"));
  const focused = document.activeElement?.dataset.chat;
  items.forEach((item, index) => {
    if (list.children[index] !== item) list.insertBefore(item, list.children[index] || null);
  });
  for (const item of [...list.children]) if (!items.includes(item)) item.remove();
  if (focused && document.activeElement?.dataset.chat !== focused) current.get(focused)?.focus({preventScroll: true});
  $("chat-title").textContent = chats.find(chat => chat.id === state.chat)?.title || "New chat";
}

function selectView(view) {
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
  state.chat = id;
  state.reply = reply;
  state.rows = [];
  closePopovers();
  setChats(false);
  renderComposer();
  selectView("chat");
  if (!reply) $("message").focus();
}

function openRun(id, view, binding = "", process = "") {
  state.run = id;
  scheduler?.clearSelection();
  state.detail = null;
  state.process = process;
  state.filter = "all";
  $("search").value = "";
  $("binding").value = binding;
  selectView(view);
  $(view + "-title").focus();
}

function renderChat() {
  const detail = state.detail?.live ? state.detail : null;
  const key = JSON.stringify([state.chat, state.rows, detail?.processes.map(({id, status}) => [id, status])]);
  if (key === state.transcriptKey && !state.reply) return;
  state.transcriptKey = key;
  const transcript = $("transcript");
  const follow = transcript.scrollHeight - transcript.scrollTop - transcript.clientHeight < 90;
  const focusRun = document.activeElement?.dataset?.run;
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
    if (turn.answer) reply.append(node("p", turn.answer, "message-text"));
    else {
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
    actions.append(inspect, node("span", date(turn.created_at), "reply-meta"));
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
    empty.append(heading(currentChat() ? "Loading conversation…" : "What would you like to work on?"));
    messages.push(empty);
  }
  transcript.replaceChildren(...messages);
  const reply = state.reply && messages.find(message => message.dataset.invocation === state.reply);
  if (reply) {
    state.reply = "";
    reply.scrollIntoView({block: "nearest"});
    reply.focus({preventScroll: true});
  } else if (follow) transcript.scrollTop = transcript.scrollHeight;
  if (!reply && focusRun) Array.from(transcript.querySelectorAll("button")).find(
    item => item.dataset.run === focusRun)?.focus({preventScroll: true});
}

function renderRunChoices() {
  const runs = [...new Map([...(state.index?.runs || []), ...state.olderRuns].map(run => [run.id, run])).values()];
  if (!state.run) state.run = runs[0]?.id || "";
  if (state.run && !runs.some(run => run.id === state.run)) {
    runs.push({id: state.run, title: state.detail?.title || "Selected invocation", agent: "", created_at: null});
  }
  $("older-runs").hidden = !(state.olderRuns.length ? state.runBefore : state.index?.before);
  const key = JSON.stringify([state.run, runs]);
  if (key === state.runKey) return;
  state.runKey = key;
  const select = $("agents-run");
  select.replaceChildren(...(runs.length ? runs.map(run => option(
    `${run.title} · ${capital(run.agent)} · ${date(run.created_at)}`, run.id))
    : [option("No invocations", "")]));
  select.value = state.run;
  select.disabled = !runs.length;
}

function observation(detail) {
  if (!detail) return state.run ? "Loading invocation…" : "Send a chat message to create an invocation.";
  if (!detail.observed) return "No OS records for this invocation yet.";
  return `${detail.live ? "Observed" : "Retained records inspected"} at ${date(detail.captured_at)} · Per invocation`;
}

function definitions(values) {
  const list = node("dl");
  for (const [label, value] of values) list.append(node("dt", label), node("dd", value ?? "—"));
  return list;
}

function renderOS() {
  const detail = state.os;
  const capture = detail ? `Observed at ${date(detail.captured_at)} · ${detail.journals} journals · ${detail.invocations} invocations`
    : "Loading workspace status…";
  const key = JSON.stringify(detail && {...detail, captured_at: null});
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
    const status = detail.active ? "Invoking agent" : hasRetainedHolds ? "Awaiting reconciliation"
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
      card.append(definitions([
        ["Declared location", capital(lane.location) || "Unavailable"],
        ["Live waiters", number(lane.ordinary_waiters + lane.finishing_waiters)],
        ["Live reserved tokens", number(lane.reserved_tokens)],
        ["Retained slots held", number(lane.retained_held)],
        ["Token capacity", lane.token_limit_owner === "provider" ? "Provider managed" : number(lane.token_limit)],
        ["Reported tokens · retained records", number(lane.reported_tokens)],
        ["Submitted attempts without a token report", number(lane.unreported_attempts)],
      ]));
      if (lane.latest_run) card.append(button("Latest binding processes", () => openRun(lane.latest_run, "agents", lane.name)));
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
    content.push(holds);
  }
  surface.replaceChildren(...content);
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

function renderInspector(process) {
  const panel = $("process-detail");
  if (!process) {
    panel.replaceChildren(heading("Process details"), node("p", "Select a process in the table."));
    return;
  }
  const detail = state.detail;
  const items = [heading(process.name), node("p", process.id, "mono"), statusBadge(process)];
  if (process.unconfirmed) items.push(node("p", "Execution unconfirmed", "status warning"));
  items.push(definitions([
    ["Role", process.role], ["Parent", process.parent], ["Configured model", process.model],
    ["Binding", process.binding], ["Reason", process.reason], ["Started", date(process.started_at)],
    ["Finished", date(process.finished_at)], ["Cleanup", process.cleanup],
  ]));
  if (process.wait?.since) items.push(node("p", `Waiting since ${date(process.wait.since)}`));
  if (process.wait?.targets?.length) items.push(node("p", `Waiting for ${process.wait.targets.join(", ")}`));
  if (process.reservations.length || process.permits.length) {
    items.push(node("p", `Resource references · ${[...process.reservations, ...process.permits].join(", ")}`));
  }
  items.push(heading("Recorded operations", "h3"));
  if (!process.attempts.length) items.push(node("p", "No operation records yet."));
  for (const attempt of process.attempts) {
    const row = node("div", null, "attempt");
    row.append(node("strong", `${attempt.kind?.replaceAll("_", " ") || "Operation"} · ${attempt.state}`),
      node("p", attempt.id, "mono"), node("p", date(attempt.at)));
    if (attempt.model) row.append(node("p", `${attempt.confirmed ? "Recorded" : "Attempted"} model · ${attempt.model}`));
    if (attempt.location) row.append(node("p", `Recorded location · ${attempt.location}`));
    if (attempt.session) row.append(node("p", `Provider session · ${attempt.session}`, "mono"));
    if (attempt.error_kind) row.append(node("p", `Failure · ${attempt.error_kind}`, "form-error"));
    items.push(row);
  }
  items.push(button("View reply", () => openChat(detail.chat_id, detail.id)),
    button("View OS resources", () => {
      selectView("os");
      $("os-title").focus();
    }));
  panel.replaceChildren(...items);
}

let processKey = "";
function renderProcesses() {
  const detail = state.detail;
  const search = $("search").value.trim().toLowerCase();
  const binding = $("binding").value;
  const processes = (detail?.processes || []).filter(process =>
    (!binding || process.binding === binding) &&
    (!search || [process.name, process.step, process.id, process.model, process.role, detail.title].some(
      value => value?.toLowerCase().includes(search))));
  const counts = processes.reduce((result, process) => {
    result[process.category] = (result[process.category] || 0) + 1;
    return result;
  }, {all: processes.length});
  const labels = {all: "All", running: "Running", preempted: "Preempted", waiting: "Waiting", finished: "Finished"};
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
  const rows = processes.filter(process => state.filter === "all" || state.filter === process.category);
  const order = {running: 0, waiting: 1, preempted: 2, other: 3, finished: 4};
  rows.sort((a, b) => state.sort ? state.direction * String(a[state.sort] || "").localeCompare(String(b[state.sort] || ""))
    : order[a.category] - order[b.category] || String(a.started_at || "").localeCompare(String(b.started_at || "")));
  const selected = rows.find(process => process.id === state.process);
  const key = JSON.stringify([state.run, rows, state.process, state.filter]);
  if (processKey === key) return;
  processKey = key;
  const focused = document.activeElement?.dataset?.process;
  const content = rows.map(process => {
    const row = node("tr", null, process === selected ? "selected" : "");
    const name = button(process.name, () => {
      state.process = process.id;
      renderProcesses();
    }, "process-name");
    name.dataset.process = process.id;
    name.setAttribute("aria-pressed", String(process === selected));
    const title = node("td");
    title.append(name);
    const status = node("td");
    status.append(statusBadge(process));
    const reason = process.unconfirmed ? `${process.reason} · Execution unconfirmed` : process.reason;
    row.append(title, node("td", capital(process.binding) || "—"), status,
      node("td", date(process.started_at), "mono"), node("td", reason));
    return row;
  });
  $("process-rows").replaceChildren(...content);
  if (focused) Array.from($("process-rows").querySelectorAll("button")).find(
    item => item.dataset.process === focused)?.focus({preventScroll: true});
  const empty = $("process-empty");
  empty.hidden = Boolean(rows.length);
  empty.textContent = detail?.processes.length ? "No processes match these filters."
    : detail ? "No processes have been recorded." : state.run ? "Loading invocation…" : "No invocations yet.";
  renderInspector(selected);
}

function render() {
  renderSidebar();
  renderRunChoices();
  if (state.view === "chat") {
    renderChat();
    updateComposer();
  } else if (state.view === "os") renderOS();
  else renderProcesses();
}

async function refresh() {
  if (state.polling) return;
  state.polling = true;
  const generation = state.generation;
  try {
    const index = await api();
    if (generation !== state.generation) return;
    if (state.root !== index.state_root_id) loadRoot(index.state_root_id);
    const priorAgents = JSON.stringify(state.index?.agents);
    scheduler?.keepHistory();
    state.index = index;
    if (JSON.stringify(index.agents) !== priorAgents) renderComposer();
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
      const detail = id ? await api("/invocation?id=" + encodeURIComponent(id)) : null;
      if (generation !== state.generation) return;
      state.detail = detail;
    }
    if (state.view !== "chat") {
      await scheduler?.monitor(generation);
      if (generation !== state.generation) return;
    }
    $("connection").textContent = "Connected";
    $("chat-list").removeAttribute("data-stale");
    const blocked = index.dispatch_blocked && state.view !== "os"
      ? "New turns are paused across chats. Open OS Monitoring → Resource holds to review unresolved work." : "";
    fieldMessage("app-error", index.host_error || (otherPending() ?
      "Pending message belongs to another workspace. Reopen the original workspace to confirm." : blocked));
    render();
  } catch (error) {
    if (generation !== state.generation) return;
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
    if (state.view !== item.dataset.view) {
      state.detail = null;
      selectView(item.dataset.view);
    }
  });
}
$("agents-run").addEventListener("change", event => openRun(event.target.value, "agents"));
$("older-runs").addEventListener("click", async () => {
  const before = state.olderRuns.length ? state.runBefore : state.index?.before;
  if (!before) return;
  const root = state.root;
  $("older-runs").disabled = true;
  try {
    const page = await api("/runs?before=" + encodeURIComponent(before));
    if (state.root !== root) return;
    state.olderRuns.push(...page.runs);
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
  draft().agent = event.target.value;
  draft().models = {};
  draft().workspace = "";
  renderComposer();
});
$("message").addEventListener("input", event => {
  draft().text = event.target.value;
  draft().error = draft().notice = "";
  updateComposer();
});
$("workspace-input").addEventListener("change", event => { draft().workspace = event.target.value; updateComposer(); });
$("include-previous").addEventListener("change", event => {
  draft().previous = event.target.checked;
  draft().previousId = draft().previous ? chatSummary()?.tail_invocation_id : null;
  draft().previousRevision = draft().previous ? scheduler?.tailRevision() : null;
  updateComposer();
});
$("public-search").addEventListener("change", event => { draft().publicSearch = event.target.checked; });
$("attach").addEventListener("click", () => $("files").click());
$("clear-files").addEventListener("click", () => {
  draft().documents = {};
  draft().fileError = "";
  updateComposer();
});
$("files").addEventListener("change", async event => {
  const active = draft();
  const fileRead = Symbol();
  const files = [...event.target.files];
  event.target.value = "";
  if (!files.length) return;
  active.readingFiles = fileRead;
  updateComposer();
  try {
    if (files.length > 64 || files.some(file => file.name.length > 128)
        || files.reduce((sum, file) => sum + file.size, 0) > 128000) {
      throw new Error("Choose up to 64 text documents totaling at most 128 KB, with names up to 128 characters.");
    }
    const contents = await Promise.all(files.map(async file => [
      file.name, new TextDecoder("utf-8", {fatal: true}).decode(await file.arrayBuffer()),
    ]));
    if (new Set(contents.map(([name]) => name)).size !== contents.length) {
      throw new Error("Use distinct names for the attached documents.");
    }
    if (active.pending || active.readingFiles !== fileRead) return;
    active.documents = Object.fromEntries(contents);
    active.error = active.fileError = "";
  } catch (error) {
    if (active.readingFiles === fileRead) {
      active.fileError = error.message + " Replace the files or clear documents before sending.";
      if (!Object.keys(active.documents).length) {
        active.error = error.message;
        active.fileError = "";
      }
    }
  } finally {
    if (active.readingFiles === fileRead) active.readingFiles = null;
    if (active === draft()) updateComposer();
  }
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
  if (state.root) state.workspaces.set(state.root, {drafts: state.drafts, chat: state.chat});
  const saved = state.workspaces.get(root);
  state.root = root;
  state.drafts = saved?.drafts || new Map();
  state.chat = saved?.chat || newDraftKey();
  state.rows = [];
  state.detail = null;
  state.os = null;
  state.run = "";
  state.olderRuns = [];
  state.runBefore = null;
  state.reply = "";
  state.index = null;
  closePopovers();
  if (root && !saved) {
    for (const envelope of storedPending()) {
      const body = envelope?.body;
      if (body?.state_root_id !== root) continue;
      const key = body.chat_id || envelope.key;
      state.drafts.set(key, {...freshDraft(), text: body.text, agent: body.agent, models: body.models,
        documents: body.documents || {}, previous: body.include_previous, publicSearch: Boolean(body.public_search),
        workspace: body.workspace_ref || "", previousId: body.expected_tail_id,
        previousRevision: body.expected_tail_revision, scheduling: body.scheduling, pending: envelope});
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
  return {
    api_version: 2, state_root_id: state.root, action, id: crypto.randomUUID().replaceAll("-", ""),
    chat_id: currentChat(), text: active.text, agent: active.agent, models: {...active.models},
    ...(active.publicSearch ? {public_search: true} : {documents: {...active.documents}}),
    include_previous: active.previous,
    ...(active.previous ? {expected_tail_id: active.previousId || null} : {}),
    ...(action === "send" ? {expected_admission_revision: context?.admission_revision || 0}
      : {target_invocation_id: context?.active_invocation_id || null}),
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
      if (!drafts.has(ack.chat_id)) {
        drafts.set(ack.chat_id, {...freshDraft(), agent: active.agent, models: active.models, workspace: active.workspace});
      }
    }
    const showReceipt = selected();
    if (showReceipt) openChat(ack.chat_id, ack.invocation_id);
    scheduler?.accepted(active, ack, showReceipt);
  } catch (error) {
    if (error.rejected && !confirming && error.code !== "state_root_changed") {
      active.pending = null;
      try { sessionStorage.removeItem(storageKey); } catch { /* In-memory draft remains. */ }
    }
    active.error = error.message;
  } finally {
    active.sending = false;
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
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey) && !event.isComposing) {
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
    $(panel).querySelector("select:not(:disabled), label:not([hidden]) input, button:not([hidden])")?.focus();
  });
}
document.addEventListener("pointerdown", event => {
  if (!popovers.some(([trigger, panel]) => $(trigger).contains(event.target) || $(panel).contains(event.target))) closePopovers();
  if (!$("chat-sidebar").contains(event.target) && !$("toggle-chats").contains(event.target)) setChats(false);
});
document.addEventListener("focusin", event => {
  const open = popovers.find(([, panel]) => !$(panel).hidden);
  if (open && !open.some(id => $(id).contains(event.target))) closePopovers();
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
