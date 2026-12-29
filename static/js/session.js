// session.js — the browser's one-time sign-in (contract K).
//
// The server prints a URL whose fragment carries a one-time code
// (`/#code=...`). It is in the fragment on purpose: a fragment is never sent to
// the server and never lands in a Referer header, so the code stays out of logs.
//
// A tab that already holds a valid cookie needs no code, so this module does not
// block on load. It redeems a code when there is one, then checks whether the
// session is accepted; only a refusal shows the notice, and the notice can be
// dismissed so the page stays usable while the operator finds the printed link.
const OVERLAY_ID = "session-overlay";

let checked = false;

export function showSignInNotice(message) {
  showNotice(message);
}

function showNotice(message) {
  let el = document.getElementById(OVERLAY_ID);
  if (!el) {
    el = document.createElement("div");
    el.id = OVERLAY_ID;
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-modal", "true");
    el.setAttribute("aria-labelledby", "session-overlay-title");
    document.body.appendChild(el);
  }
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

  const status = document.createElement("p");
  status.className = "status-line";
  status.id = "session-overlay-status";
  status.textContent = message || "";

  const retry = document.createElement("button");
  retry.className = "primary";
  retry.type = "button";
  retry.textContent = "I opened the link — check again";
  retry.addEventListener("click", async () => {
    el.hidden = true;
    const ok = await redeem();
    if (!ok) showNotice("Still no session. Open the printed link in this tab.");
  });

  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.textContent = "Dismiss";
  dismiss.addEventListener("click", () => { el.hidden = true; });

  card.append(title, body, status, retry, dismiss);
  el.appendChild(card);
  el.hidden = false;
}

function clearFragment() {
  // Drop the spent code from the address bar with history.replaceState, which
  // keeps the tab's history, so a reload cannot try to spend it again. The
  // printed link carries only this one parameter, so the whole fragment goes.
  history.replaceState(null, "", location.pathname + location.search);
}

async function redeem() {
  // signinCodeFromHash reads the fragment only (lib.js): a `?code=` in the query
  // would already have been sent to the server and logged, which is what the
  // fragment avoids.
  const code = signinCodeFromHash(location.hash);
  if (!code) return false;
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
    showNotice(`Could not sign in: ${e.message}`);
    return false;
  }
}

/** True when this tab holds a session the server issued.

 * `/api/healthz` answers without a key and says `"required"` either way, so it
 * cannot tell a signed-in tab from a stranger. `/api/config` is the probe: it
 * is a read-only GET that needs the session, so only its status carries the
 * answer.
 */
async function sessionAccepted() {
  try {
    const res = await fetch("/api/config", { cache: "no-store" });
    return res.status !== 401 && res.status !== 403;
  } catch {
    return false;
  }
}

/**
 * Spend the code in the URL, then decide whether the app may boot.
 *
 * Returns true when the server will answer this tab. Idempotent: the first call
 * does the work, later calls report the same answer.
 */
export async function initSession() {
  if (checked) return sessionAccepted();
  checked = true;
  if (await redeem()) return true;
  if (await sessionAccepted()) return true;
  showNotice("");
  return false;
}
