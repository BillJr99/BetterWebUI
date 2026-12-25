// session.js — the browser's one-time sign-in (contract K).
//
// The server prints a URL whose fragment carries a one-time code
// (`/#code=...`). It is in the fragment on purpose: a fragment is never sent to
// the server and never lands in a Referer header, so the code stays out of
// logs. This module redeems it for a session cookie, removes it from the
// address bar, and shows a plain notice when there is no code to redeem.
const OVERLAY_ID = "session-overlay";

function showNotice() {
  let el = document.getElementById(OVERLAY_ID);
  if (!el) {
    el = document.createElement("div");
    el.id = OVERLAY_ID;
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-modal", "true");
    el.setAttribute("aria-labelledby", "session-overlay-title");
    document.body.appendChild(el);
  }
  el.hidden = false;
  el.innerHTML = "";
  const card = document.createElement("div");
  card.className = "session-card";

  const title = document.createElement("h2");
  title.id = "session-overlay-title";
  title.textContent = "Open the link printed at start";

  const body = document.createElement("p");
  body.textContent =
    "This page cannot reach the server until it signs in. Start BetterWebUI and open the link its console prints. " +
    "If that link is gone, run: python3 scripts/new_session_url.py";

  const code = document.createElement("p");
  code.className = "status-line";
  code.id = "session-overlay-status";

  const retry = document.createElement("button");
  retry.className = "primary";
  retry.type = "button";
  retry.textContent = "I opened the link — check again";
  retry.addEventListener("click", () => { el.hidden = true; void redeem(); });

  card.append(title, body, code, retry);
  el.appendChild(card);
}

function clearFragment() {
  // history.replaceState keeps the tab's history and drops the code from the
  // address bar, so a later reload does not try to spend it again.
  history.replaceState(null, "", location.pathname + location.search);
}

async function redeem() {
  const params = new URLSearchParams(location.hash.slice(1));
  const code = params.get("code");
  if (!code) {
    showNotice();
    return false;
  }
  try {
    const res = await fetch("/api/session/redeem", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code }),
    });
    if (!res.ok) throw new Error(`${res.status}`);
    clearFragment();
    return true;
  } catch (e) {
    const status = document.getElementById("session-overlay-status");
    if (status) status.textContent = `Could not sign in: ${e.message}`;
    showNotice();
    return false;
  }
}

let started = false;

/** Redeem the code in the URL, then let the app boot. Idempotent. */
export async function initSession() {
  if (started) return true;
  started = true;
  return await redeem();
}
