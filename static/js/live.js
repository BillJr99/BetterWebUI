// live.js - the live task pane (contract V): picture, current step, approval,
// pause / resume / stop and "do this instead" for a running AutoGUI task.
//
// Every call goes to BetterWebUI's own server, never straight to AutoGUI, so
// the service key stays on the server. The browser only reads what the panel
// renders; all text from the server is set with textContent or as an image
// source, never innerHTML.
import { api } from "./api.js";
import { state } from "./state.js";
import { updateRightRailVisibility } from "./panels.js";

const PICTURE_INTERVAL_MS = 1000;
const STATE_INTERVAL_MS = 1000;

let pollTimer = null;
let taskId = null;
let lastApprovalId = null;

/** Where the followed task id survives a reload. One tab, one pane. */
const TASK_KEY = "bwui.liveTask";

function el(id) {
  return document.getElementById(id);
}

function setText(id, text) {
  const node = el(id);
  if (node) node.textContent = text || "";
}

function show(id, on) {
  const node = el(id);
  if (node) node.hidden = !on;
}

function setMessage(text) {
  setText("live-message", text || "");
}

function setControlsEnabled(on) {
  document.querySelectorAll("#live-controls button").forEach((b) => { b.disabled = !on; });
}

export function setLiveTask(id) {
  taskId = id || null;
  lastApprovalId = null;
  try {
    if (taskId) sessionStorage.setItem(TASK_KEY, taskId);
    else sessionStorage.removeItem(TASK_KEY);
  } catch {
    // A blocked storage cannot hide the pane; following still works this tab.
  }
  if (!id) {
    stopPolling();
    renderIdle();
    return;
  }
  // Following a task is the point of the pane: start polling at once, and keep
  // it running even when the pane is closed, so reopening it is already live.
  startPolling();
}

export function currentLiveTask() {
  return taskId;
}

function renderIdle() {
  show("live-empty", true);
  show("live-picture", false);
  setText("live-step", "");
  setText("live-status", "");
  setText("live-message", "");
  setText("live-title", "Live Task");
  show("live-approval", false);
  setControlsEnabled(false);
}

async function post(path, body) {
  try {
    return await api(`/api/services/autogui/task/${encodeURIComponent(taskId)}${path}`, {
      method: "POST",
      json: body || {},
    });
  } catch (e) {
    setMessage(e.body ? String(e.body).slice(0, 300) : e.message);
    return null;
  }
}

/** True when AutoGUI's own answer says the step worked. */
function accepted(result) {
  if (!result) return false;
  if (result.ok === false) return false;
  const inner = result.result;
  if (inner && typeof inner === "object" && inner.ok === false) return false;
  return true;
}

async function refresh() {
  if (!taskId) return;
  let data;
  try {
    data = await api(`/api/services/autogui/task/${encodeURIComponent(taskId)}/live`);
  } catch (err) {
    // A restored id whose task is gone must not leave the pane looking empty
    // while still claiming to follow it: fall back to idle and stop following.
    if (err && err.status === 404) {
      setLiveTask(null);
      return;
    }
    return;
  }
  show("live-empty", false);
  setText("live-title", `Live Task ${String(data.task_id).slice(0, 8)}`);
  setText("live-status", data.status || "unknown");
  setText("live-step", data.step ? String(data.step) : "");

  const approval = data.approval;
  const hasApproval = Boolean(approval && approval.approval_id);
  show("live-approval", hasApproval);
  if (hasApproval) {
    lastApprovalId = approval.approval_id;
    // All three come from the server: textContent, so nothing injects markup.
    setText("live-approval-tool", approval.tool_name || "tool");
    setText("live-approval-args", JSON.stringify(approval.args || {}, null, 2));
    setText("live-approval-reason", approval.reason || "");
  }

  setControlsEnabled(true);
  const resumeBtn = el("live-resume");
  if (resumeBtn) resumeBtn.disabled = !data.paused;

  await picture();
}

async function picture() {
  if (!taskId) return;
  let data;
  try {
    data = await api(`/api/services/autogui/task/${encodeURIComponent(taskId)}/live/picture`);
  } catch (_) {
    return;
  }
  const img = el("live-picture");
  if (!img) return;
  if (data.image_b64) {
    img.src = `data:image/${data.format || "png"};base64,${data.image_b64}`;
    img.hidden = false;
  } else if (data.error) {
    img.hidden = true;
    setText("live-step", data.error);
  }
}

export function startPolling() {
  stopPolling();
  refresh();
  pollTimer = setInterval(() => {
    // The server allows one picture a second; reading state costs nothing.
    refresh();
  }, Math.max(PICTURE_INTERVAL_MS, STATE_INTERVAL_MS));
}

export function stopPolling() {
  clearInterval(pollTimer);
  pollTimer = null;
}

function wire() {
  // The pane's toggle button is wired in main.js, next to the plan and files
  // toggles, so each control has exactly one listener. Every id here goes
  // through getElementById: `$` is document.querySelector, which needs a '#'.
  el("live-pane-close")?.addEventListener("click", () => setLivePaneVisible(false));
  el("live-approve")?.addEventListener("click", async () => {
    if (!lastApprovalId) return;
    const result = await post("/approve-step", { approval_id: lastApprovalId, approved: true });
    if (!accepted(result)) {
      // AutoGUI refused (409, or an error envelope): the old state stays on
      // screen and the refusal is said out loud rather than shown as success.
      setMessage("AutoGUI refused that decision. The step is still waiting.");
      await refresh();
      return;
    }
    lastApprovalId = null;
    await refresh();
  });
  el("live-deny")?.addEventListener("click", async () => {
    if (!lastApprovalId) return;
    const result = await post("/approve-step", { approval_id: lastApprovalId, approved: false });
    if (!accepted(result)) {
      setMessage("AutoGUI refused that decision. The step is still waiting.");
      await refresh();
      return;
    }
    lastApprovalId = null;
    await refresh();
  });
  // A control's answer is checked with accepted(), not truthiness: a refusal is
  // {"ok":false}, which is truthy, so `if (await post(...))` would have shown
  // "paused" after AutoGUI said no.
  const send = async (path, body, onOk) => {
    const result = await post(path, body);
    if (!accepted(result)) {
      setMessage((result && result.error) || "AutoGUI refused that change.");
      await refresh();
      return;
    }
    onOk();
  };

  el("live-pause")?.addEventListener("click", () => send("/pause", {}, () => setText("live-status", "paused")));
  el("live-resume")?.addEventListener("click", () => send("/resume", {}, () => setText("live-status", "running")));
  el("live-stop")?.addEventListener("click", () => send("/stop", {}, () => setText("live-status", "stopped")));
  el("live-redirect-send")?.addEventListener("click", async () => {
    const input = el("live-redirect-text");
    const text = input ? input.value.trim() : "";
    if (!text) return;
    await send("/redirect", { text }, () => {
      if (input) input.value = "";
      setMessage("");
    });
  });
}

export function setLivePaneVisible(on) {
  state.livePaneVisible = on;
  const pane = el("live-pane");
  if (pane) pane.hidden = !on;
  const btn = el("toggle-live-btn");
  if (btn) btn.setAttribute("aria-pressed", on ? "true" : "false");
  updateRightRailVisibility();
  // Opening the pane always polls again, even after it was closed: reopening is
  // the moment a stale picture would otherwise sit on screen for a full second.
  if (on && taskId) startPolling();
}

export function initLivePanel() {
  wire();
  // A reload loses the module's memory, so a running task would otherwise sit in
  // an empty pane. The id is kept per tab; a task that is gone answers 404 and
  // the pane falls back to idle on its own.
  let saved = null;
  try {
    saved = sessionStorage.getItem(TASK_KEY);
  } catch {
    return;
  }
  if (saved) setLiveTask(saved);
}
