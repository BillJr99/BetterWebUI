// live.js - the live task pane (contract V): picture, current step, approval,
// pause / resume / stop and "do this instead" for a running AutoGUI task.
//
// Every call goes to BetterWebUI's own server, never straight to AutoGUI, so
// the service key stays on the server. The browser only reads what the panel
// renders; all text from the server is set with textContent or as an image
// source, never innerHTML.
import { api } from "./api.js";
import { $, state } from "./state.js";
import { updateRightRailVisibility } from "./panels.js";

const PICTURE_INTERVAL_MS = 1000;
const STATE_INTERVAL_MS = 1000;

let pollTimer = null;
let taskId = null;
let lastApprovalId = null;

function setText(id, text) {
  const el = document.getElementById(id);
  if (el) el.textContent = text || "";
}

function show(id, on) {
  const el = document.getElementById(id);
  if (el) el.hidden = !on;
}

export function setLiveTask(id) {
  taskId = id || null;
  lastApprovalId = null;
  renderIdle();
  if (id) startPolling();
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
  show("live-approval", false);
  document.querySelectorAll("#live-controls button").forEach((b) => { b.disabled = true; });
}

async function post(path, body) {
  try {
    return await api(`/api/services/autogui/task/${encodeURIComponent(taskId)}${path}`, {
      method: "POST",
      json: body || {},
    });
  } catch (e) {
    setText("live-message", e.body ? String(e.body).slice(0, 300) : e.message);
    return null;
  }
}

async function refresh() {
  if (!taskId) return;
  let data;
  try {
    data = await api(`/api/services/autogui/task/${encodeURIComponent(taskId)}/live`);
  } catch (_) {
    return;
  }
  show("live-empty", false);
  setText("live-title", `Live Task ${data.task_id.slice(0, 8)}`);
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

  document.querySelectorAll("#live-controls button").forEach((b) => { b.disabled = false; });
  const resumeBtn = document.getElementById("live-resume");
  if (resumeBtn) resumeBtn.disabled = !data.paused;

  await picture();
}

async function picture() {
  let data;
  try {
    data = await api(`/api/services/autogui/task/${encodeURIComponent(taskId)}/live/picture`);
  } catch (_) {
    return;
  }
  const img = document.getElementById("live-picture");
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
  $("toggle-live-btn")?.addEventListener("click", () => setLivePaneVisible(!state.livePaneVisible));
  $("live-pane-close")?.addEventListener("click", () => setLivePaneVisible(false));
  $("live-approve")?.addEventListener("click", async () => {
    if (!lastApprovalId) return;
    await post("/approve-step", { approval_id: lastApprovalId, approved: true });
    lastApprovalId = null;
    await refresh();
  });
  $("live-deny")?.addEventListener("click", async () => {
    if (!lastApprovalId) return;
    await post("/approve-step", { approval_id: lastApprovalId, approved: false });
    lastApprovalId = null;
    await refresh();
  });
  $("live-pause")?.addEventListener("click", () => post("/pause"));
  $("live-resume")?.addEventListener("click", () => post("/resume"));
  $("live-stop")?.addEventListener("click", () => post("/stop"));
  $("live-redirect-send")?.addEventListener("click", async () => {
    const input = $("live-redirect-text");
    const text = input ? input.value.trim() : "";
    if (!text) return;
    await post("/redirect", { text });
    if (input) input.value = "";
  });
}

export function setLivePaneVisible(on) {
  state.livePaneVisible = on;
  const pane = $("live-pane");
  if (pane) pane.hidden = !on;
  const btn = $("toggle-live-btn");
  if (btn) btn.setAttribute("aria-pressed", on ? "true" : "false");
  updateRightRailVisibility();
  if (!on) stopPolling();
}

export function initLivePanel() {
  wire();
}
