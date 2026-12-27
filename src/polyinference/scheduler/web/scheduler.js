"use strict";

// The workspace owns messages and receipt confirmation. This adapter projects
// scheduling decisions and passes explicit user intent to the same host.
function createWorkspaceScheduler() {
  const enabled = () => Boolean(state.index?.scheduler_available);
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const priorities = ["auto", "low", "mid", "high", "top"];
  const repeats = {daily: "Daily", weekdays: "Weekdays", weekly: "Weekly", monthly: "Monthly",
    first_monday: "First Monday of each month", interval: "Custom interval"};
  function repeatName(item) {
    if (item.repeat !== "interval") return repeats[item.repeat];
    const hours = item.interval_minutes % 60 === 0;
    const n = hours ? item.interval_minutes / 60 : item.interval_minutes;
    const unit = hours ? "hour" : "minute";
    return n === 1 ? "Every " + unit : "Every " + n + " " + unit + "s";
  }

  const hasLater = item => item.remaining > 0 || Boolean(item.until_cancelled && item.remaining == null);
  const repeatSummary = item => repeatName(item) + (item.until_cancelled ? " · Until cancelled" : " × " + item.count);

  function stagedSchedule(item) {
    const next = item.schedule_target;
    const timing = next.remaining === 0 ? "Once" : repeatSummary({...next, count: next.remaining + 1});
    return "From occurrence " + next.occurrence + " · " + date(next.release_at) + " · " + timing;
  }

  function cancellationScope(item) {
    if (item.status !== "cancelled" || !(item.until_cancelled || item.occurrence < item.count)) return "";
    if (item.remaining === 0) return "Series cancelled";
    return hasLater(item) ? "Only this occurrence cancelled" : "";
  }
  const times = {release_at: "Earliest start", target_at: "Desired finish",
    stop_sending_at: "Stop new sends", expires_at: "Hard expiry"};
  const selected = () => draft().scheduling || {priority: "auto"};
  function scheduledInput() {
    const active = draft();
    if (!active.previous || !active.previousId) return null;
    const input = state.rows.find(row => row.id === active.previousId)?.scheduling;
    return input?.status === "scheduled" || (input?.status === "paused" && Date.parse(input.release_at) > Date.now())
      ? input : null;
  }
  function draftSchedule() {
    const values = selected();
    const active = draft();
    // A follow-up can't run before its input. Start its default runtime
    // allowance with that occurrence. Never copy the series or its limits.
    if (values.release_at || active.pending || active.immediateFor === active.previousId) return values;
    const input = scheduledInput();
    return input ? {...values, release_at: input.release_at} : values;
  }
  // Between a Send acknowledgement and the next index poll, the chat may
  // not appear in the sidebar yet. Top still belongs to the accepted work.
  const acknowledged = new Set();
  // A promotion made while Send is crossing the network belongs to the
  // exact draft. Never change the fingerprint or promote a different chat.
  const pendingTop = new WeakSet();
  const terminal = status => ["completed", "failed", "cancelled"].includes(status);
  // The transcript is fetched after the index. A reply can settle between
  // the reads. Never offer a correction or Top action for a finished turn.
  const currentLive = () => {
    const id = chatSummary()?.active_invocation_id;
    return id && !state.rows.some(row => row.id === id && terminal(row.status)) ? id : null;
  };
  const outstanding = () => {
    const summary = chatSummary();
    if (acknowledged.has(currentChat()) || currentLive()) return true;
    if (!summary?.queued_count) return false;
    return !state.rows.some(row => row.id === summary.tail_invocation_id)
      || state.rows.some(row => !terminal(row.status));
  };
  const revisionOf = id => state.rows.find(row => row.id === id)?.scheduling?.input_revision;
  function occurrenceOf(id) {
    const input = state.rows.find(row => row.id === id)?.scheduling;
    return input?.repeat ? input.occurrence : null;
  }
  function tailRevision() {
    const id = chatSummary()?.tail_invocation_id;
    draft().previousOccurrence = occurrenceOf(id);
    return revisionOf(id);
  }
  function pinned(settings) {
    const values = {...settings};
    const occurrence = draft().previous && draft().previousOccurrence;
    if (occurrence) values.included_occurrence = occurrence;
    else delete values.included_occurrence;
    return values;
  }
  function preferences() {
    if (!enabled()) return {};
    const revision = draft().previousRevision;
    const context = chatSummary();
    // An accepted turn can start while its follow-up crosses the network.
    // Keep the observed queue target and admission count in the same receipt.
    const waiting = !currentLive() && $("send").dataset.action === "queue" && context?.progress_invocation_id;
    return {scheduling: pinned(draftSchedule()), ...(revision ? {expected_tail_revision: revision} : {}),
      ...(waiting ? {target_invocation_id: waiting, expected_admission_revision: context.admission_revision} : {})};
  }
  const isTop = item => (item?.effective_priority || item?.priority) === "top";
  const friendly = value => capital(value?.replaceAll("_", " "));
  function statusReason(item) {
    const reason = item.reason;
    const label = friendly(item.status);
    if (!reason || reason === label || reason === "available") return "";
    if (reason === "Waiting for a worker checkpoint") return "A worker will be free at a safe checkpoint";
    if (reason === "Waiting for a ready step") return "Preparing the next step";
    if (reason === "Waiting for the scheduled start" && item.status === "scheduled") return "";
    if (reason === "Waiting for the previous turn or a worker") return "Previous turn or worker still busy";
    if (reason === "Waiting for the included exchange") return "Previous reply needed";
    if (reason === "account concurrency") return "All account slots are in use";
    if (reason === "account window") return "Account quota exhausted";
    if (reason === "shared account reservation") return "Another request has reserved the remaining allowance";
    if (reason === "shared account cap") return "Shared account limit reached";
    if (reason === "shared account ledger unavailable") return "Checking the shared account allowance again";
    if (reason === "scheduled quota reserve") return "Quota reserved for scheduled work";
    if (reason === "physical pool busy") return "All provider slots are in use";
    if (reason === "unknown account availability") return "Waiting for updated account availability";
    if (reason === "Paused before the next step") return "Resume to allow the next step";
    if (reason === "Cancelled at a safe checkpoint") return "No further steps will start";
    if (reason.startsWith(label + " ")) return capital(reason.slice(label.length + 1));
    return reason;
  }
  const duration = seconds => {
    if (seconds == null) return "Unknown";
    const minutes = Math.floor(seconds / 60);
    if (!minutes) return Math.floor(seconds) + "s";
    if (minutes < 60) return minutes + "m " + Math.floor(seconds % 60) + "s";
    return Math.floor(minutes / 60) + "h " + minutes % 60 + "m";
  };
  function priorityOptions(select) {
    select.replaceChildren(...priorities.map(value => option(capital(value), value)));
  }

  // Ordinary drafts are tab-scoped. Corrections, reads in flight and
  // failed storage still need a warning when the user leaves.
  const corrections = new Map();
  window.addEventListener("beforeunload", event => {
    const dirty = drafts => [...drafts.values()].some(value => !value.pending &&
      (value.readingFiles || (state.storageFailed && (value.text || value.scheduling || Object.keys(value.documents).length))));
    if (corrections.size || dirty(state.drafts) || [...state.workspaces.values()].some(root => dirty(root.drafts))) {
      event.preventDefault();
      event.returnValue = true;
    }
  });

  const toast = node("div", "", "scheduler-toast");
  toast.setAttribute("role", "status");
  toast.hidden = true;
  let hideToast;
  function notify(message, error = false) {
    clearTimeout(hideToast);
    toast.textContent = message;
    toast.hidden = false;
    toast.classList.toggle("form-error", error);
    hideToast = setTimeout(() => { toast.hidden = true; }, error ? 9000 : 3500);
  }

  const dialog = node("dialog", null, "scheduler-dialog");
  dialog.setAttribute("aria-labelledby", "schedule-heading");
  document.body.append(toast, dialog);
  const dialogBody = node("div", null, "schedule-content");
  const dialogTitle = heading("");
  dialogTitle.id = "schedule-heading";
  const dialogHead = node("div", null, "schedule-heading");
  const close = button("×", () => dialog.close());
  close.setAttribute("aria-label", "Close");
  dialogHead.append(dialogTitle, close);
  dialog.append(dialogHead, dialogBody);
  function show(title, ...content) {
    dialogTitle.textContent = title;
    dialogBody.replaceChildren(...content);
    dialog.showModal();
  }

  const selector = $("scheduling");
  const top = button("↑ Top", promote, "schedule-top");
  top.id = "chat-top";
  const independent = button("Separate chat", () => openChat(newDraftKey()), "quiet");
  independent.id = "independent";
  independent.title = "Start independently in a new chat without this exchange or its files";
  const timing = button("Schedule", scheduleDialog);
  timing.id = "schedule-open";
  timing.setAttribute("aria-haspopup", "dialog");
  const priorityCaption = selector.parentElement.querySelector(".sr-only");
  priorityCaption.textContent = "Priority";
  priorityCaption.className = "selector-caption";
  const modelCaption = node("span", "Model", "selector-caption");
  $("models-toggle").before(modelCaption);
  selector.parentElement.after(timing);
  $("chat-title").after(independent, top);
  independent.hidden = timing.hidden = top.hidden = true;
  const more = $("schedule-note");
  const contextNote = node("span");
  $("context-option").append(contextNote);
  const priorReply = button("Use last completed occurrence", () => {
    const id = chatSummary()?.prior_occurrence;
    if (!id || !revisionOf(id)) return;
    Object.assign(draft(), {previous: true, publicSearch: false, previousId: id, previousRevision: revisionOf(id),
      previousOccurrence: occurrenceOf(id)});
    $("include-previous").checked = true;
    saveDrafts();
    updateComposer();
  }, "quiet");
  priorReply.hidden = true;
  $("context-option").after(priorReply);
  // A failed poll does not render the composer. Freeze only fresh links
  // until reconnected. An earlier uncertain send still needs confirmation.
  const disconnected = () => $("chat-list").hasAttribute("data-stale");
  new MutationObserver(() => {
    if (enabled() && disconnected() && state.view === "chat" && draft().previous) updateComposer();
  }).observe($("chat-list"), {attributes: true, attributeFilter: ["data-stale"]});
  const advance = button("Preview request", () => scheduleDialog(true), "quiet");
  more.before(advance);
  const steer = button("Steer this request", () => {
    if (!steer.disabled) void submit("steer");
  });
  $("queue").before(steer);
  steer.hidden = true;
  selector.addEventListener("change", () => {
    draft().scheduling = {...selected(), priority: selector.value};
    saveDrafts();
    updateComposer();
  });

  const activeAction = () => enabled() ? currentLive() ? "queue" : "send" : "steer";
  function groupModels(selector, options) {
    if (selector.dataset.grouped) return;
    selector.dataset.grouped = "true";
    const groups = new Map();
    const keep = selector.value;
    const entries = [...selector.options];
    for (const tier of ["Frontier", "Solid worker", "Small worker"]) {
      const ids = new Set(options.filter(item => item.tier === tier).map(item => item.id));
      if (ids.size) groups.set(tier, entries.filter(entry => ids.has(entry.value)));
    }
    if (groups.size < 2) return;
    // Keep Auto and unrecognized custom routes as separate choices.
    for (const [label, choices] of groups) {
      const group = node("optgroup");
      group.label = label;
      group.append(...choices);
      selector.append(group);
    }
    selector.value = keep;
  }

  function describeModels() {
    const fields = agent()?.fields || [];
    const selectors = $("models").querySelectorAll("select");
    const selected = modelChoices();
    const names = [];
    let metered = false;
    for (const [index, field] of fields.entries()) {
      const selector = selectors[index];
      if (!selector) continue;
      const options = field.options;
      const paid = options.some(o => !o.disabled_reason && o.billing === "metered");
      for (const entry of selector.options) {
        if (!entry.value || entry.dataset.routeLabel) continue;
        const route = options.find(o => o.id === entry.value);
        if (!route) continue;
        // Keep the model and location supplied by the host. Identical
        // names can be served by distinct machines and billing plans.
        if (route.id === "auto") {
          if (paid) entry.textContent += " · May use metered routes";
        } else if (route.billing) {
          const billing = route.billing === "local" ? "" : " · " + capital(route.billing);
          const named = route.id !== route.location || options.some(o => o !== route &&
            o.model === route.model && o.location === route.location);
          entry.textContent += billing + (named ? " · " + route.id : "");
          if (route.tier) entry.textContent += " · " + route.tier;
        }
        entry.dataset.routeLabel = "true";
      }
      groupModels(selector, options);
      const route = selected[index];
      if (!route) continue;
      metered ||= route.billing === "metered" || route.id === "auto" && paid;
      const caption = route.id === "auto" ? "Auto" :
        route.billing && route.billing !== "local" ? capital(route.billing) + " · " + route.id + " · " + route.model :
          route.id !== "local" ? route.id + " · " + route.model : route.model;
      names.push(caption);
    }
    if (names.length) {
      const toggle = $("models-toggle");
      toggle.textContent = names.join(" / ");
      toggle.title = "Models · " + [...selectors].map(s => s.selectedOptions[0]?.textContent).filter(Boolean).join(" / ");
      toggle.setAttribute("aria-label", toggle.title);
    }
    return metered;
  }

  function composer(pending) {
    const summary = chatSummary();
    const live = currentLive();
    const busy = outstanding();
    const settings = draftSchedule();
    const active = draft();
    const available = enabled();
    priorityCaption.classList.toggle("sr-only", !available);
    modelCaption.hidden = !available;
    const previous = active.previous && active.previousId;
    const version = active.previousRevision ? " v" + active.previousRevision : "";
    const occurrence = state.rows.find(row => row.id === summary?.prior_occurrence)?.scheduling?.occurrence;
    const fromSeries = previous && previous === summary?.prior_occurrence;
    const changed = available && active.previous && (!previous || (!fromSeries && (previous !== summary?.tail_invocation_id ||
      ["failed", "cancelled"].includes(summary?.tail_status))) ||
      (active.previousOccurrence && active.previousOccurrence !== occurrenceOf(previous)) ||
      (active.previousRevision && active.previousRevision !== revisionOf(previous)));
    priorReply.hidden = !available || !occurrence || Boolean(previous);
    priorReply.disabled = pending;
    priorReply.textContent = "Use reply from occurrence " + (occurrence || "");
    contextNote.textContent = previous ? " · " + (active.previousOccurrence
      ? "Occurrence " + active.previousOccurrence + " · " : "")
      + previous.slice(0, 8) + version : occurrence ? " · waits for the next scheduled reply" : "";
    if (available && !active.previous && !state.rows.some(row => row.id === summary?.tail_invocation_id)) {
      $("include-previous").disabled = true;
    }
    const staleLink = available && previous && disconnected();
    if (!pending && (changed || staleLink)) {
      $("send").disabled = $("queue").disabled = true;
      fieldMessage("send-error", staleLink
        ? "Waiting for the workspace to reconnect and check the selected reply. You can still edit this draft."
        : "The previous exchange changed. Review the latest reply and reselect context in More options.");
    }
    if (available && !selector.dataset.ready) {
      priorityOptions(selector);
      selector.dataset.ready = "true";
    } else if (!available && (selector.dataset.ready || state.index)) {
      selector.replaceChildren(option("Off", ""));
      delete selector.dataset.ready;
    }
    selector.disabled = pending || !available;
    selector.value = available ? settings.priority : "";
    selector.classList.toggle("top-priority", available && settings.priority === "top");
    timing.hidden = top.hidden = advance.hidden = !available;
    timing.disabled = pending || Boolean(active.readingFiles);
    advance.disabled = pending || $("send").disabled;
    timing.classList.toggle("planned", Boolean(settings.release_at || settings.target_at ||
      settings.stop_sending_at || settings.expires_at));
    timing.textContent = settings.repeat ? repeatName(settings) :
      settings.release_at ? "Scheduled" : timing.classList.contains("planned") ? "Timed" : "Schedule";
    const repeat = settings.repeat ? " · " + repeatSummary(settings) : "";
    const planned = [settings.release_at && "Starts " + date(settings.release_at) + repeat,
      settings.target_at && "Desired finish " + date(settings.target_at)].filter(Boolean).join(" · ");
    timing.title = planned || "Schedule or preview this request";
    const envelope = active.pending;
    if (envelope?.promoteAfterSend) pendingTop.add(active);
    if (!pending && pendingTop.delete(active)) toast.hidden = true;
    const waitingTop = pendingTop.has(active);
    if (waitingTop && envelope && !envelope.promoteAfterSend) {
      // Keep the intent beside the pending receipt, outside the fingerprinted
      // request body. Reloading a tab still requires explicit confirmation.
      envelope.promoteAfterSend = true;
      const key = pendingPrefix + envelope.body.state_root_id + ":" + envelope.body.id;
      try { sessionStorage.setItem(key, JSON.stringify(envelope)); }
      catch { active.notice = "Keep this tab open to confirm the pending Top request."; }
    }
    const currentTop = busy ? isTop(summary?.scheduling) : settings.priority === "top";
    top.classList.toggle("top-priority", currentTop && !waitingTop);
    top.textContent = waitingTop ? "↑ Top pending" : "↑ Top";
    top.disabled = waitingTop;
    top.title = waitingTop ? "Requested for this chat when Send is confirmed"
      : pending ? "Prioritize this chat as soon as Send is confirmed"
      : busy ? "Give Top priority to all unfinished requests in this chat"
      : "Set Top priority for the next message";
    if (available && describeModels() && !busy && !pending) {
      top.title += ". The selected models may use metered routes within your limits.";
    }
    top.setAttribute("aria-label", "Top · " + top.title);
    if (available) {
      $("queue").hidden = true;
      if (modelChoices().some(route => route?.id === "auto")) {
        const workspaceName = active.workspace && $("workspace-input").selectedOptions[0]?.text;
        $("destination").textContent = ["Auto routing", workspaceName].filter(Boolean).join(" · ");
      }
      if (active.workspace && !pending) {
        $("search-option").hidden = true;
        if (active.publicSearch) {
          active.publicSearch = $("public-search").checked = false;
          active.notice = "Public search was cleared for this workspace.";
          fieldMessage("send-status", active.notice);
        }
      }
      const future = !live && summary?.scheduling?.status === "scheduled";
      const waiting = scheduledInput();
      const queue = !pending && busy && !live && (!future || waiting);
      // The receipt enables Top immediately. A follow-up also needs the
      // target and revision from the chat index before it can be queued.
      const refreshing = queue && !summary?.progress_invocation_id;
      if (refreshing && !active.previous && !active.publicSearch) {
        $("mode").textContent = "No earlier replies included";
      }
      if (queue) {
        const label = refreshing ? "Updating…" : "Queue";
        $("send").dataset.action = refreshing ? "refreshing" : "queue";
        if (refreshing) $("send").disabled = advance.disabled = true;
        $("send").title = $("send").textContent = label;
        $("send").setAttribute("aria-label", label);
      }
      $("send").classList.toggle("queue-action", Boolean(queue && !refreshing));
      // Queue is a separate, explicit choice even for a steering adapter.
      const target = live && state.rows.find(row => row.id === live);
      steer.hidden = !target || pending || !agent()?.steer_supported || active.agent !== summary.executing_agent_id
        || !Object.entries(target.models).every(([role, model]) => active.models[role] === model.binding)
        || active.previous || active.publicSearch || active.workspace || Object.keys(active.documents).length > 0
        || timing.classList.contains("planned");
      steer.disabled = $("send").disabled;
      independent.hidden = !busy || pending;
      const files = previous && state.rows.find(row => row.id === previous)?.documents?.length;
      const exchange = previous && ((waiting ? "Waits for the scheduled reply from " : "Next turn uses the message and reply from ") +
        previous.slice(0, 8) + version + "." +
        (files ? " Reattach any previous files you need." : ""));
      if (!pending && busy) {
        const hint = refreshing ? (acknowledged.has(currentChat()) ? "Last request accepted. " : "")
          + "Updating chat." + (active.text.trim() ? " Your draft is unsent." : "")
          : previous ? exchange
          : future ? "New turn without prior context. Scheduled work keeps its start time."
          : "Queue a new turn without prior context." + (steer.hidden ? " Steering unavailable." : "");
        fieldMessage("send-status", hint);
      } else if (!pending && previous) {
        fieldMessage("send-status", exchange);
      } else if (!pending && !busy && summary?.queued_count
          && $("send-status").textContent === "Waiting for capacity or an earlier turn.") {
        fieldMessage("send-status", "");
      }
      if (!pending && planned) {
        const prior = $("send-status").textContent;
        fieldMessage("send-status", [planned, prior].filter(Boolean).join(" · "));
      }
      if (!pending && (changed || staleLink)) fieldMessage("send-status", "");
    } else {
      independent.hidden = steer.hidden = true;
    }
    more.textContent = available ? "Unsent drafts stay in this tab across reloads. Scheduling applies to one submission."
      : "Direct mode · Scheduling, preview and managed controls are unavailable.";
  }

  function reset() {
    acknowledged.clear();
    showTitles = outstandingOnly = false;
    pageStart = 0;
    lastItems = [];
    lastSubscriptions = [];
    dialog.close();
    toast.hidden = true;
    osPanel.replaceChildren();
    agentPanel.replaceChildren();
  }

  async function promote() {
    const active = draft();
    if (active.sending || active.pending) {
      pendingTop.add(active);
      updateComposer();
      notify("Top pending · Applies when Send is confirmed in this tab.");
    } else if (outstanding()) {
      await control({action: "top", chat_id: currentChat()});
    } else {
      draft().scheduling = {...selected(), priority: "top"};
      saveDrafts();
      updateComposer();
    }
  }

  function accepted(active, receipt, selected) {
    const promoteAfterSend = pendingTop.delete(active);
    if (receipt.state_root_id !== state.root || !enabled()) return;
    if (selected) acknowledged.add(receipt.chat_id);
    if (promoteAfterSend) {
      toast.hidden = true;
      void control({action: "top", chat_id: receipt.chat_id});
    }
  }

  function sidebar(element, chat) {
    acknowledged.delete(chat.id);
    const item = chat.scheduling;
    element.classList.toggle("has-top", Boolean(isTop(item) && item.actions?.length));
    if (!item) return;
    const stateLabel = item.repeat ? repeatName(item) + " · Occurrence " + item.occurrence
      + " " + item.status : friendly(item.status);
    const series = chat.series_totals;
    const count = number(series ? series.calls : chat.completed_requests);
    element.lastChild.textContent = [stateLabel, count + (count === "1" ? " call" : " calls")].join(" · ");
    const calls = count + " completed model or MCP " + (count === "1" ? "call" : "calls")
      + (series ? " in this series" : "");
    const parts = [stateLabel, isTop(item) && "Top", calls,
      series?.answers && series.answers + (series.answers === 1 ? " answer retained" : " answers retained"),
      item.status === "scheduled" && item.release_at && date(item.release_at),
      statusReason(item), !item.repeat && chat.reason, chat.partial_progress && "Older activity partially observed"];
    element.title = [chat.title, ...new Set(parts.filter(Boolean))].join(" · ");
    element.setAttribute("aria-label", element.title);
  }

  function localTime(iso) {
    const value = new Date(iso);
    return new Date(value.getTime() - value.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }

  function fileCopies(names, editing = false) {
    if (!names.length) return [];
    const files = node("details", null, "schedule-files");
    files.open = names.length <= 3;
    files.append(node("summary", "Attached files · " + names.length),
      node("p", editing ? "This request keeps the saved copies. Cancel and submit again to replace them."
        : "Each run uses these copies. Later changes on disk or in other chats won’t update them."));
    for (const name of names) files.append(node("bdi", name));
    return [files];
  }

  function scheduleDialog(preview = false, item = null, turn = null) {
    const form = node("form", null, "schedule-options");
    const settings = item ? item.schedule_target : draftSchedule();
    const root = state.root;
    let requestId = crypto.randomUUID().replaceAll("-", "");
    function command(action, values) {
      return {action, id: item.id, state_root_id: root, revision: item.revision,
        series_revision: item.series_revision, occurrence: item.occurrence,
        effective_occurrence: settings.occurrence, request_id: requestId, scheduling: values};
    }
    form.innerHTML = `
      <p>Times use <strong id="zone"></strong>. Keep the workspace host running. Results appear in this chat.</p>
      <p>Earliest start is when work can begin. If you need an answer by a certain time, set a finish target and leave time for the reply.</p>
      <label>Priority<select id="preview-priority"></select></label>
      <label>Earliest start<input type="datetime-local" name="release_at"></label>
      <label>Repeat<select name="repeat"><option value="">Once</option></select></label>
      <label hidden>Interval length<input name="period" type="number" min="1" step="1" value="1"></label>
      <label hidden>Interval unit<select name="unit"><option value="hours">Hours</option><option value="minutes">Minutes</option></select></label>
      <label hidden>Ends<select name="end"><option value="count">After a set number of runs</option><option value="until_cancelled">Until cancelled</option></select></label>
      <label hidden>Occurrences, including the first<input type="number" name="count" value="2" min="2" max="366"></label>
      <p id="series-note" hidden>Each occurrence reuses this request. After downtime, only the latest due run can start if its window is still open.</p>
      <label>Desired finish · soft target<input type="datetime-local" name="target_at"></label>
      <details><summary>Hard limits</summary>
        <label>Stop new sends<input type="datetime-local" name="stop_sending_at"></label>
        <label>Hard expiry<input type="datetime-local" name="expires_at"></label>
        <p>Stopping sends still allows earlier replies until expiry. These limits cannot recall external actions.</p>
      </details>
      <p id="schedule-error" role="alert" class="form-error" hidden></p>
      <div class="schedule-actions">
        <button type="button" id="preview-request">Preview</button>
        <button type="submit" class="primary">Apply to draft</button>
      </div>
      <div class="schedule-preview" role="status" hidden></div>`;
    const fields = form.elements;
    const output = form.querySelector(".schedule-preview");
    const priority = fields["preview-priority"];
    priorityOptions(priority);
    priority.value = settings.priority;
    form.querySelector("#zone").textContent = timezone;
    const copies = item ? fileCopies(turn?.documents || [], true) : fileCopies(Object.keys(draft().documents));
    if (item) {
      priority.parentElement.hidden = true;
      form.querySelector("[type=submit]").textContent = "Save schedule";
      const scope = settings.occurrence > item.occurrence
        ? "The current run keeps its original timing. " : "";
      const zone = settings.timezone && settings.timezone !== timezone
        ? " Calendar repeats keep the " + settings.timezone + " time zone." : "";
      form.querySelector("p").after(node("p", scope + "Changes start with occurrence " + settings.occurrence
        + " (" + date(settings.release_at) + "). The count includes that run. Choose Once to end after it." + zone));
    }
    for (const name of Object.keys(times)) {
      if (settings[name]) fields[name].value = localTime(settings[name]);
    }
    fields.expires_at.closest("details").open = Boolean(settings.stop_sending_at || settings.expires_at);
    for (const [value, label] of Object.entries(repeats)) fields.repeat.append(option(label, value));
    fields.repeat.value = item && settings.remaining === 0 ? "" : settings.repeat || "";
    fields.end.value = settings.until_cancelled ? "until_cancelled" : "count";
    fields.count.value = item ? Math.max(2, settings.remaining + 1) : settings.count || 2;
    if (settings.interval_minutes) {
      const hours = settings.interval_minutes % 60 === 0;
      fields.unit.value = hours ? "hours" : "minutes";
      fields.period.value = hours ? settings.interval_minutes / 60 : settings.interval_minutes;
    }
    const seriesNote = form.querySelector("#series-note");
    const calendarNote = seriesNote.textContent;
    let serial = 0;
    function sync() {
      serial++;
      output.hidden = true;
      form.querySelector("p").after(...copies);
      fields.end.parentElement.hidden = fields.end.disabled = !fields.repeat.value;
      fields.count.parentElement.hidden = fields.count.disabled = !fields.repeat.value || fields.end.value !== "count";
      fields.count.required = !fields.count.disabled;
      const interval = fields.repeat.value === "interval";
      for (const input of [fields.period, fields.unit]) {
        input.parentElement.hidden = input.disabled = !interval;
      }
      fields.period.required = interval;
      fields.period.max = fields.unit.value === "hours" ? "24" : "1440";
      seriesNote.hidden = !fields.repeat.value;
      seriesNote.textContent = interval
        ? "Intervals use elapsed time, so local hours can change when the clocks change. " + calendarNote
        : calendarNote;
      fields.release_at.required = Boolean(item || fields.repeat.value);
      form.querySelector("#schedule-error").hidden = true;
    }
    sync();
    form.addEventListener("input", () => {
      requestId = crypto.randomUUID().replaceAll("-", "");
      sync();
    });
    function read() {
      if (!form.reportValidity()) return null;
      const values = item ? {} : {priority: priority.value};
      for (const name of Object.keys(times)) {
        const raw = fields[name].value;
        if (!raw) continue;
        const chosen = new Date(raw);
        if (!Number.isFinite(+chosen) || localTime(chosen) !== raw) {
          throw new Error(times[name] + " does not exist in " + timezone + ".");
        }
        // Preserve the exact instant of an unchanged field, including an
        // inherited start in the second hour of a clock change.
        values[name] = settings[name] && localTime(settings[name]) === raw ? settings[name] : chosen.toISOString();
      }
      if (fields.repeat.value) Object.assign(values, {
        repeat: fields.repeat.value, timezone: settings.timezone || timezone,
        ...(fields.end.value === "until_cancelled" ? {until_cancelled: true} : {count: Number(fields.count.value)}),
      });
      if (values.repeat === "interval") {
        values.interval_minutes = Number(fields.period.value) * (fields.unit.value === "hours" ? 60 : 1);
      }
      return values;
    }
    form.addEventListener("submit", async event => {
      event.preventDefault();
      try {
        const values = read();
        if (!values) return;
        if (item) {
          const error = form.querySelector("#schedule-error");
          error.textContent = "";
          error.hidden = false;
          form.inert = true;
          try {
            const ok = await control(command("reschedule", values), error);
            if (ok && form.isConnected) dialog.close();
          } finally {
            form.inert = false;
          }
          return;
        }
        draft().scheduling = values;
        draft().immediateFor = !values.release_at && scheduledInput() ? draft().previousId : null;
        saveDrafts();
        dialog.close();
        updateComposer();
      } catch (error) {
        fieldMessage("schedule-error", error.message);
      }
    });
    const previewRequest = async () => {
      const request = ++serial;
      try {
        const values = read();
        if (!values) return;
        if (!item && $("send").disabled) {
          throw new Error($("send-error").textContent || "Complete the message and model selection to preview.");
        }
        const body = item ? command("preview_schedule", values)
          : {...submission($("send").dataset.action), scheduling: pinned(values)};
        output.hidden = false;
        output.replaceChildren(node("p", "Checking workspace settings…"));
        const result = await api(item ? "/scheduler" : "/preview", body);
        if (request !== serial || !form.isConnected) return;
        output.replaceChildren(heading("Preview", "h3"), node("p", result.message), definitions([
          ["Priority", capital(priority.value)], ["Repeat", values.repeat ? repeatSummary(values) : "Once"],
          ["Times shown in", timezone],
          ...(values.repeat && values.timezone && values.timezone !== timezone
            ? [["Series time zone", values.timezone]] : []),
          ...Object.entries(times).map(([key, label]) => [label, date((result.window || values)[key])]),
          ...(result.window?.missed ? [["Skipped occurrences", result.window.missed]] : []),
          ...(result.window?.next_release_at ? [["Next start", date(result.window.next_release_at)]] : []),
          ...(result.window?.next_expires_at ? [["Next expiry", date(result.window.next_expires_at)]] : []),
          ...(result.window?.last_release_at && result.window.next_release_at !== result.window.last_release_at
            ? [["Last start", date(result.window.last_release_at)],
              ...(result.window.last_expires_at ? [["Last expiry", date(result.window.last_expires_at)]] : [])] : []),
        ]));
        output.append(...copies);
        if (result.window?.occurrence) {
          output.append(node("p", "Starting with occurrence " + result.window.occurrence
            + ". Expiry times assume each run starts on time."));
          const catchUp = values.stop_sending_at || values.expires_at
            ? "Only the latest due run can start on restart, if its window is still open."
            : "If the host misses several starts, only the latest due run can start on restart.";
          output.append(node("p", "You can close the browser. Keep the workspace host awake. " + catchUp));
        }
        output.append(node("p", "Hard expiry includes the workspace time limit from activation. "
          + "An earlier explicit expiry always applies."));
        if (result.routes) output.append(routes(result.routes, true));
        output.append(node("p", "No provider or tool contacted. Estimates may change."));
        output.scrollIntoView({block: "nearest"});
      } catch (error) {
        if (request !== serial || !form.isConnected) return;
        output.hidden = true;
        form.querySelector("p").after(...copies);
        fieldMessage("schedule-error", error.message);
      }
    };
    fields["preview-request"].addEventListener("click", previewRequest);
    show(item ? "Edit schedule" : "Schedule & preview", form);
    if (preview === true) void previewRequest();
  }

  const inFlight = new Set();
  let controlOrder = 0;
  async function control(command, errorPanel = null) {
    const root = state.root;
    const view = state.view;
    const chat = state.chat;
    const run = state.run;
    const visible = () => view === state.view && chat === state.chat && run === state.run;
    // Only suppress duplicate clicks on the same revision. A chat-wide
    // promotion can cover a new Send even before an older Top reply arrives.
    const key = command.id && [root, command.id, command.revision, command.action, command.priority].join(":");
    if (key && inFlight.has(key)) {
      const message = "Still waiting for that change to be confirmed.";
      if (errorPanel) errorPanel.textContent = message;
      else notify(message);
      return false;
    }
    const order = ++controlOrder;
    if (key) inFlight.add(key);
    try {
      const receipt = await api("/scheduler", {state_root_id: root, ...command});
      if (root !== state.root) return false;
      if (visible() && order === controlOrder) notify(receipt.message);
      return true;
    } catch (error) {
      if (root !== state.root) return false;
      const message = error.rejected ? error.message : "Receipt unavailable. Check the latest status before retrying.";
      if (errorPanel?.isConnected && dialog.open) errorPanel.textContent = message;
      else if (visible()) notify(message, true);
      return false;
    } finally {
      if (key) inFlight.delete(key);
      if (root === state.root) {
        state.generation++;
        void refresh();
      }
    }
  }

  const correctionKey = item => state.root + ":" + item.id;
  function editDialog(item, turn) {
    const key = correctionKey(item);
    const saved = corrections.get(key);
    const revision = saved?.revision ?? item.revision;
    const editor = node("textarea");
    editor.value = saved?.text ?? turn.text;
    editor.maxLength = 12000;
    editor.setAttribute("aria-label", "Corrected message");
    editor.addEventListener("input", () => corrections.set(key, {revision, text: editor.value}));
    const error = node("p", "", "form-error");
    error.setAttribute("role", "alert");
    const actions = node("div", null, "schedule-actions");
    const apply = button("Apply correction", async () => {
      apply.disabled = editor.readOnly = true;
      const ok = await control({id: item.id, action: "edit", revision, text: editor.value}, error);
      apply.disabled = editor.readOnly = false;
      if (ok) {
        corrections.delete(key);
        if (editor.isConnected) dialog.close();
      }
    }, "primary");
    const discard = button("Discard correction", () => {
      corrections.delete(key);
      dialog.close();
    });
    const stale = revision !== item.revision || !item.actions.includes("edit");
    apply.disabled = stale;
    actions.append(discard, apply);
    show("Edit queued request", node("p", stale
      ? "This request has changed. Copy your draft if needed. Nothing else was submitted."
      : (hasLater(item) ? "This changes the message for this occurrence and all remaining repeats. "
          : "This changes only the unsent message. ") + "Attachments, timing and limits stay in place."),
      ...fileCopies(turn.documents, true), editor, error, actions);
    editor.focus();
    dialog.onclose = () => {
      dialog.onclose = null;
      state.transcriptKey = "";
      if (state.view === "chat") renderChat();
    };
  }

  function controls(item, turn) {
    const bar = node("div", null, "schedule-actions");
    function request(action, extra) {
      return control({id: item.id, action, revision: item.revision, ...extra});
    }
    if (item.actions.includes("priority")) {
      const change = button(capital(item.priority) + " ▾", () => {
        const choices = node("div", null, "schedule-actions");
        for (const value of priorities) {
          const choose = button(capital(value), () => {
            dialog.close();
            void request("priority", {priority: value});
          });
          choose.setAttribute("aria-pressed", String(value === item.priority));
          choices.append(choose);
        }
        show("Change priority", node("p", "Top takes priority at the next safe checkpoint. Earlier Top requests go first."
          + (hasLater(item) ? " This change affects only this occurrence." : "")), choices);
      });
      change.title = "Change priority";
      change.setAttribute("aria-label", "Change priority · " + capital(item.priority));
      bar.append(change);
    }
    if (turn && (item.actions.includes("edit") || corrections.has(correctionKey(item)))) {
      bar.append(button(corrections.has(correctionKey(item)) ? "Review correction" : "Edit queued request",
        () => editDialog(item, turn)));
    }
    if (item.actions.includes("reschedule")) {
      bar.append(button("Edit schedule", () => scheduleDialog(false, item, turn)));
    }
    for (const action of item.actions) {
      if (!["pause", "resume", "cancel", "cancel_series"].includes(action)) continue;
      const label = friendly(action) + (hasLater(item) && action !== "cancel_series" ? " occurrence" : "");
      bar.append(button(label, () => {
        const prompt = action === "cancel_series" ? "Cancel this occurrence and all remaining repeats?"
          : hasLater(item) ? "Cancel only this occurrence and keep later repeats?" : "Cancel this request?";
        if (action.startsWith("cancel") && !window.confirm(prompt + " Outstanding operations may still finish.")) return;
        void request(action);
      }));
    }
    for (const action of bar.children) {
      action.dataset.run = item.id + ":" + action.textContent;
    }
    return bar;
  }

  function priorityBadge(item) {
    const priority = capital(item.effective_priority || item.priority);
    const label = item.priority === "auto" && item.effective_priority ? "Auto → " + priority : priority;
    return node("span", isTop(item) ? "↑ Top" : label, isTop(item) ? "status top-priority" : "status");
  }

  function steering(notice, steer) {
    if (steer.delivery !== "undelivered") return;
    notice.append(button("Restore draft", () => {
      const active = draft();
      if (active.pending || active.sending || active.text || Object.keys(active.documents).length) {
        notify("Keep or clear the current draft first. Your correction remains in this chat.", true);
        return;
      }
      active.text = steer.text;
      active.notice = "Correction restored. Sending it starts a new turn.";
      saveDrafts();
      renderComposer();
      $("message").focus();
    }, "quiet"));
  }

  function linkedReply(item, turn) {
    if (!turn.included_run) return "";
    if (item.included_occurrence) return "Linked to occurrence " + item.included_occurrence;
    if (item.status === "running") return "Using previous reply";
    return item.reason === "Waiting for the included exchange" ? "" : "Linked to previous reply";
  }

  function turn(reply, turn) {
    const item = turn.scheduling;
    if (!enabled() || !item?.status) return;
    const active = item.actions.length || corrections.has(correctionKey(item));
    const header = reply.querySelector(".reply-heading");
    const pinned = Object.values(turn.models).filter(m => m.binding && m.binding !== "auto");
    const aliases = pinned.filter(m => m.binding !== m.location).map(m => m.binding);
    if (aliases.length) header.append(node("span", aliases.join(" / "), "reply-meta"));
    header.append(priorityBadge(item));
    if (item.input_revision != null) header.append(node("span", "Input v" + item.input_revision, "reply-meta"));
    if (item.after_reply_seconds != null) {
      header.append(node("span", duration(item.after_reply_seconds) + " after previous reply", "reply-meta"));
    }
    if (item.target_met === false) header.append(node("span", "Finish target missed", "status warning"));
    if (item.target_state === "Overdue") header.append(node("span", "Past finish target", "status warning"));
    if (item.target_state === "At risk") header.append(node("span", "Finish target at risk", "status warning"));
    const line = reply.querySelector(".message-text");
    if (line && !turn.answer && !turn.error) {
      const next = item.next_event || (item.status === "scheduled" && item.release_at);
      line.textContent = [friendly(item.status), statusReason(item),
        linkedReply(item, turn),
        item.wait_seconds >= 1 && "Step wait " + duration(item.wait_seconds),
        next && (item.status === "scheduled" ? "Starts " : "Next check ") + date(next)
          + (item.status === "scheduled" ? " · " + timezone : ""),
        item.release_at && item.status === "paused" && "Scheduled start " + date(item.release_at),
        item.cutoff && item.status === "paused" && "Projected expiry " + date(item.cutoff),
        item.target_at && "Desired finish " + date(item.target_at),
        item.status === "paused" && (item.release_at || item.cutoff || item.target_at) && timezone]
        .filter(Boolean).join(" · ");
    }
    if (item.repeat) reply.append(node("p", [repeatName(item), "Occurrence " + item.occurrence
      + (!active && item.count ? " of " + item.count : ""),
      active && !item.schedule_staged && (item.until_cancelled ? "Until cancelled" : item.remaining + " remaining"),
      cancellationScope(item), item.missed && item.missed + " missed"]
      .filter(Boolean).join(" · "), "reply-meta"));
    if (item.schedule_staged) reply.append(node("p", stagedSchedule(item), "reply-meta"));
    if (active && item.repeat && (item.actions.includes("pause") || item.actions.includes("resume"))) {
      const paused = item.actions.includes("resume");
      const hint = paused ? "" : "Pause holds this request until you resume it. ";
      const after = paused && hasLater(item)
        ? " If this run expires, later runs can proceed. After downtime, check which run is paused." : "";
      reply.append(node("p", hint + "Time limits still apply." + after, "reply-meta"));
    }
    if (active) reply.append(controls(item, turn));
  }

  const osPanel = node("section", null, "schedule-list");
  const agentPanel = node("section", null, "schedule-list");
  let showTitles = false;
  let outstandingOnly = false;
  const pageSize = 75;
  let pageStart = 0;
  let lastItems = [];
  let lastSubscriptions = [];
  $("os-data").before(osPanel);
  $("agents-observation").before(agentPanel);
  // A hidden monitor is not polled. Keep filters and open receipts, but
  // never present their old controls as current while a new view loads.
  const refreshNotes = new Map();
  for (const [view, panel] of [[$("os-view"), osPanel], [$("agents-view"), agentPanel]]) {
    const pending = node("p", "Refreshing scheduler status…", "observation");
    refreshNotes.set(panel, pending);
    panel.before(pending);
    panel.hidden = true;
    new MutationObserver(() => {
      if (view.hidden) {
        panel.hidden = true;
        pending.hidden = false;
      }
    }).observe(view, {attributes: true, attributeFilter: ["hidden"]});
  }
  const unknown = "Unknown";
  const count = value => value == null ? unknown : number(value);
  const money = value => value == null ? unknown : (value / 1e6).toLocaleString(undefined,
    {style: "currency", currency: "USD", currencyDisplay: "code", maximumFractionDigits: 6});

  function quotaWindow(window) {
    const {seconds, unit} = window;
    // Older saved routes distinguish fixed intervals by their reset date.
    const kind = window.kind || (window.next_reset ? "fixed" : "rolling");
    const span = seconds % 60 ? count(seconds) + " s" :
      seconds % 3600 ? count(seconds / 60) + " min" : count(seconds / 3600) + " h";
    const label = window.calendar === "month" ? "Calendar month" : capital(kind) + " " + span;
    const available = window.protected ? " available after reserve" : " available";
    const facts = [[label + " · " + unit + available, count(window.remaining) + " / " + count(window.limit)]];
    if (window.protected) facts.push(["Protected for scheduled work", count(window.protected)]);
    if (window.next_reset) facts.push(["Window reset", date(window.next_reset)]);
    if (window.next_expiry) {
      const units = window.expiring === 1 ? unit.slice(0, -1) : unit;
      facts.push([window.estimated ? "Estimated usage expiry" : "Next usage expiry",
        count(window.expiring) + " " + units + " · " + date(window.next_expiry)]);
    }
    return definitions(facts);
  }

  function usagePeriod(minutes) {
    return minutes === 10080 ? "Weekly" : minutes === 1440 ? "Daily" :
      minutes % 60 ? minutes + " min" : (minutes / 60) + " h";
  }

  function planOverview(plan) {
    const line = node("div", null, "schedule-subscription");
    const label = {available: "Within plan limits", limited: "Plan limit blocks new calls",
      unknown: "Waiting for current plan limits", off: "Plan monitoring off"}[plan.state];
    line.append(node("strong", "Codex CLI · " + label));
    for (const [minutes, percent, reset] of plan.windows || []) {
      line.append(node("span", usagePeriod(minutes) + " · " + number(percent) + "% used · resets " + date(reset)));
    }
    if (plan.state === "limited" || plan.state === "unknown") {
      line.append(node("span", "Auto can use another eligible model, including local. Pinned models stay fixed. "
        + "Open Schedule → Preview in chat to check routes for a draft."));
    }
    const detail = [plan.observed_at && "Checked " + date(plan.observed_at), plan.observed_at && timezone,
      plan.models.length + (plan.models.length === 1 ? " model" : " models")];
    const evidence = node("span", detail.filter(Boolean).join(" · "), "reply-meta");
    evidence.title = plan.models.join(", ");
    line.append(evidence);
    return line;
  }

  // Use the same allowlist for local previews and dispatch observations.
  // Account identifiers, endpoint URLs and raw responses never belong here.
  function routes(options, preview = false) {
    const group = node("div", null, "schedule-routes");
    if (!options?.length) return group;
    group.append(heading(preview ? "Model routes" : "Model routes at the last decision", "h3"));
    for (const route of options) {
      const card = node("details", null, "schedule-route");
      card.dataset.route = [route.role, route.id].join("/");
      const state = route.eligible === false ? "Unavailable" : route.selected ? (preview ? "Suggested" : "Selected") :
        ({run: "Eligible", wait: "Waiting", reject: "Ineligible", expired: "Expired"}[route.state]
          || (route.eligible ? "Eligible" : unknown));
      const summary = node("summary", [state, route.role, route.id, route.model, capital(route.billing)].filter(Boolean).join(" · "));
      const info = [
        ["Location", capital(route.location) || unknown], ["Quality bracket", count(route.bracket)],
        ["Route slots in use", count(route.active) + " / " + count(route.capacity)],
        ["Account slots in use", count(route.account_active) + " / " + count(route.account_capacity)],
        ["Quota", route.quota_known ? "Known" : unknown],
      ];
      if (route.evaluated_at) info.push(["Evaluated", date(route.evaluated_at)]);
      if (route.plan_observed) info.push(["Codex plan checked", date(route.plan_observed)]);
      for (const [minutes, percent, reset] of route.plan_windows || []) {
        const period = usagePeriod(minutes);
        info.push([period + " Codex usage", number(percent) + "% used · resets " + date(reset)]);
      }
      if (route.wake_at) info.push(["Next route check", date(route.wake_at)]);
      card.append(summary, node("p", route.reason, "reply-meta"), definitions(info));
      for (const window of route.windows || []) card.append(quotaWindow(window));
      card.append(definitions([["Estimated cost", money(route.estimated_microusd)],
        ["Estimated duration per call", route.estimated_seconds == null ? unknown : number(route.estimated_seconds) + "s"],
        ...(route.recent_median_seconds == null ? [] :
          [["Recent median", number(route.recent_median_seconds) + "s · " + route.duration_samples + " calls"]]),
        ["Reasoning effort", capital(route.effort) || unknown],
        ["Output tokens", count(route.output_tokens)], ["Verified token limit", count(route.verified_total_tokens)]]));
      group.append(card);
    }
    return group;
  }

  function details(item) {
    const facts = node("div", null, "schedule-facts");
    const settled = item.attempts - item.unsettled_attempts;
    const failureRate = settled && item.failures != null ?
      (item.failures / settled).toLocaleString(undefined, {style: "percent", maximumFractionDigits: 1}) : "—";
    facts.append(definitions([
      ["Request", item.id], ["Input version", item.input_revision], ["Control revision", item.revision],
      ...(item.included_run ? [["Linked reply", (item.included_occurrence
        ? "Occurrence " + item.included_occurrence + " · " : "") + item.included_run.slice(0, 8)]] : []),
      ["Task status", friendly(item.status)], ...(item.outcome_detail ? [["Task outcome", item.outcome_detail]] : []),
      ["Priority", capital(item.priority) + " → " + capital(item.effective_priority)],
      ["Last route decision", item.selection_reason || "No decision recorded"],
      ["Binding", item.binding || unknown], ["Sent", item.sent == null ? "Unconfirmed" : item.sent ? "Yes" : "No"],
      ["Evidence", item.evidence || unknown], ["Model attempts", count(item.attempts)],
      ...(Array.isArray(item.document_matches) ? [["Document matches by lookup",
        item.document_matches.length ? item.document_matches.map(value =>
          value == null ? unknown : value === 1 ? "1 match" : value + " matches").join(" → ")
          : "No document lookup recorded"]] : []),
      ["Retries", count(item.retries)], ["Unsettled", count(item.unsettled_attempts)],
      ["Attempt failures", count(item.failures)], ["Failure rate (settled)", failureRate],
      ...("reported_tokens" in item ? [["Reported tokens", count(item.reported_tokens)]] :
        [["Accounted tokens", count(item.tokens)]]),
      ...(item.unsettled_attempts ? [["Reserved tokens", count(item.reserved_tokens)]] : []),
      ...(item.unreported_token_estimate == null ? [] :
        [["Estimated tokens (unreported)", count(item.unreported_token_estimate)]]),
      ["Estimated cost", money(item.estimated_microusd)],
    ]), definitions([
      ["Time zone", timezone], ["Submitted", date(item.created_at)], ["Queue position", item.position],
      ["Age", duration(item.age_seconds)],
      ...(item.seconds_since_release == null ? [] :
        [["Since scheduled start", duration(item.seconds_since_release)]]),
      ...(item.finished_at ? [["Finished", date(item.finished_at)]] : []),
      ...(item.previous_reply_seconds == null ? [] : [["Previous reply wait", duration(item.previous_reply_seconds)]]),
      ...(item.after_reply_seconds == null ? [] : [["After previous reply", duration(item.after_reply_seconds)]]),
      ["Step wait", duration(item.wait_seconds)], ["Eligible", duration(item.eligible_seconds)],
      ...(item.model_receipt_seconds == null ? [] : [["Time to model receipts", duration(item.model_receipt_seconds)]]),
      ...(item.oldest_handoff_at ? [["Oldest pending handoff", date(item.oldest_handoff_at)]] : []),
      ["Last progress", date(item.last_progress)],
      ["Next event", date(item.next_event || (item.status === "scheduled" && item.release_at))],
      ["Earliest start", date(item.release_at)], ["Desired finish", date(item.target_at)],
      ["Stop new sends", date(item.stop_sending_at)], ["Hard expiry", date(item.cutoff)],
      ["Estimated step start", date(item.estimated_start)],
      ["Estimated step finish", item.status === "running" && !item.estimated_finish
        ? "Still running · finish time unknown" : date(item.estimated_finish)],
      ["Policy time", item.policy_ms == null ? unknown : item.policy_ms + " ms"],
      ...(item.target_at ? [["Target outcome", item.status === "cancelled" ? "Withdrawn"
        : item.target_met == null ? item.target_state || "—" : item.target_met ? "Met" : "Missed"]] : []),
      ...(item.repeat ? [["Repeat", repeatName(item) + " · " + item.timezone],
        ...(cancellationScope(item) ? [["Cancellation", cancellationScope(item)]] : []),
        ["Occurrence", item.occurrence],
        ...(item.schedule_staged ? [["Schedule change", stagedSchedule(item)]]
          : item.actions.length ? [["Remaining", item.until_cancelled ? "Until cancelled" : item.remaining]] : []),
        ["Skipped occurrences", item.missed || 0]] : []),
    ]));
    return facts;
  }

  function row(item, expanded) {
    const card = node("details", null, "schedule-item");
    card.dataset.objective = item.id;
    card.open = expanded;
    const summary = node("summary");
    const label = friendly(item.status);
    const when = item.finished_at ? "Finished " + date(item.finished_at)
      : item.release_at && item.status === "scheduled" ? "for " + date(item.release_at)
      : item.release_at && item.status === "paused" ? "Scheduled start " + date(item.release_at)
      : item.created_at && "Submitted " + date(item.created_at);
    const description = [label, statusReason(item), when].filter(Boolean);
    summary.append(node("strong", item.title), " ", priorityBadge(item), " ", node("span", label));
    if (item.target_state) summary.append(" ", node("span", item.target_state, "status warning"));
    if (description.length > 1) summary.append(" ", node("span", description.slice(1).join(" · "), "reply-meta"));
    card.append(summary);
    function expand() {
      if (!card.open || card.children.length > 1) return;
      const actions = controls(item);
      actions.prepend(button("Open chat", () => openChat(item.chat_id, item.id)));
      if (state.view === "os") actions.append(button("View processes", () => openRun(item.id, "agents")));
      card.append(actions, details(item), routes(item.routes));
    }
    card.addEventListener("toggle", expand);
    if (expanded) expand();
    return card;
  }

  async function monitor(generation) {
    const os = state.view === "os";
    const panel = os ? osPanel : agentPanel;
    if (!enabled()) {
      panel.replaceChildren(node("p", "Direct mode · Scheduler controls are unavailable.", "observation"));
      delete panel.dataset.selection;
    } else {
      const {items, subscriptions = []} = await api("/scheduler");
      if (generation !== state.generation) return;
      if (os) {
        lastItems = items;
        lastSubscriptions = subscriptions;
      }
      renderMonitor(os, items);
    }
    refreshNotes.get(panel).hidden = true;
    panel.hidden = false;
  }

  function monitorOptions() {
    const options = node("div", null, "schedule-actions");
    const search = node("input");
    search.type = "search";
    search.autocomplete = "off";
    search.setAttribute("aria-label", "Filter scheduled work");
    const refresh = (from = 0) => {
      pageStart = Math.max(0, from);
      renderMonitor(true, lastItems);
    };
    const titles = button("Show chat titles", () => {
      showTitles = !showTitles;
      if (!showTitles) search.value = "";
      refresh();
    });
    titles.title = "Reveal chat titles from the sidebar in this tab. Titles can include message text.";
    const filter = button("Outstanding only", () => {
      outstandingOnly = !outstandingOnly;
      refresh();
    });
    search.addEventListener("input", () => refresh());
    const previous = button("Previous page", () => refresh(pageStart - pageSize));
    const next = button("Next page", () => refresh(pageStart + pageSize));
    const range = node("span", null, "reply-meta");
    range.setAttribute("role", "status");
    options.append(titles, filter, search, previous, range, next);
    return options;
  }

  function monitorPage(header, items, names) {
    const [titles, filter, previous, next] = header.querySelectorAll("button");
    const search = header.querySelector("input");
    titles.textContent = showTitles ? "Hide chat titles" : "Show chat titles";
    titles.setAttribute("aria-pressed", String(showTitles));
    filter.setAttribute("aria-pressed", String(outstandingOnly));
    search.placeholder = showTitles ? "Title, ID, agent, status, priority" : "ID, agent, status, priority";
    // Chat titles are opt-in. Never consult hidden titles or send the search to the server.
    if (showTitles) for (const chat of state.index.chats) names.set(chat.id, chat.title);
    const query = search.value.trim().toLocaleLowerCase();
    const matches = items.filter(item => {
      if (outstandingOnly && terminal(item.status)) return false;
      return !query || [item.id, item.title, names.get(item.chat_id), friendly(item.status),
        item.priority, item.effective_priority].some(value => value?.toLocaleLowerCase().includes(query));
    });
    const total = matches.length;
    pageStart = Math.min(pageStart, Math.floor(Math.max(0, total - 1) / pageSize) * pageSize);
    const end = Math.min(pageStart + pageSize, total);
    const range = header.querySelector('[role="status"]');
    const label = total ? (pageStart + 1) + "–" + end + " of " + total : "No matches";
    if (range.textContent !== label) range.textContent = label;
    next.hidden = previous.hidden = total <= pageSize;
    next.disabled = end >= total;
    previous.disabled = pageStart === 0;
    return matches.slice(pageStart, end);
  }

  function renderMonitor(os, items) {
    const panel = os ? osPanel : agentPanel;
    const open = item => !terminal(item.status);
    const pending = items.filter(open).length;
    const scheduled = items.filter(item => item.status === "scheduled").length;
    const title = os ? "Scheduled work · " + pending + " outstanding · " + scheduled + " scheduled · "
      + items.length + " total" : "Request details";
    if (panel.dataset.selection !== (os ? "all" : state.run) || !panel.firstChild) {
      const header = node("div");
      header.append(heading(title));
      if (os) header.append(node("div", null, "schedule-subscriptions"), monitorOptions());
      panel.replaceChildren(header);
      panel.dataset.selection = os ? "all" : state.run;
    }
    panel.querySelector("h2").textContent = title;
    if (os) {
      const overview = panel.querySelector(".schedule-subscriptions");
      const signature = JSON.stringify(lastSubscriptions);
      if (overview.dataset.plans !== signature) {
        overview.replaceChildren(...lastSubscriptions.map(planOverview));
        overview.dataset.plans = signature;
      }
    }
    const names = new Map();
    const list = os ? monitorPage(panel.firstChild, items, names) : items.filter(item => item.id === state.run);
    const current = new Map([...panel.querySelectorAll(".schedule-item")].map(card => [card.dataset.objective, card]));
    list.forEach((item, index) => {
      const name = names.get(item.chat_id);
      if (name) item = {...item, title: name + " · " + item.title};
      let card = current.get(item.id);
      const key = JSON.stringify(item);
      if (!card) card = row(item, !os);
      else if (card.dataset.snapshot !== key) {
        const focus = card.contains(document.activeElement) ? document.activeElement : null;
        const updated = row(item, card.open);
        const expanded = new Set([...card.querySelectorAll("[data-route][open]")].map(el => el.dataset.route));
        let routeFocus;
        for (const route of updated.querySelectorAll("[data-route]")) {
          route.open = expanded.has(route.dataset.route);
          if (focus?.closest("[data-route]")?.dataset.route === route.dataset.route) {
            routeFocus = route.querySelector("summary");
          }
        }
        card.replaceWith(updated);
        card = updated;
        if (focus) {
          const next = [...card.querySelectorAll("button")].find(button => button.textContent === focus.textContent);
          (routeFocus || next || card.querySelector("summary")).focus({preventScroll: true});
        }
      }
      current.delete(item.id);
      card.dataset.snapshot = key;
      if (panel.children[index + 1] !== card) panel.insertBefore(card, panel.children[index + 1] || null);
    });
    for (const card of current.values()) card.remove();
  }

  return {accepted, activeAction,
    clearSelection: () => agentPanel.replaceChildren(), composer,
    monitor, preferences, reset, sidebar, steering, tailRevision, turn};
}
