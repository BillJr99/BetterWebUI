/**
 * session.ts — sign in to BetterWebUI before a global setup configures it.
 *
 * /api/config and /api/test/* need the session cookie (contract K). The setups
 * use a bare `request.newContext()`, which starts with an empty jar, so this
 * redeems a one-time code with the service key and returns a context that
 * carries the cookie. GUI_SERVICE_KEY comes from the runner.
 *
 * A context here is not a browser tab, so it sends no Origin of its own; every
 * call adds this server's own Origin, which is what makes the cookie count.
 */
import fs from 'fs';
import path from 'path';

import { APIRequestContext, Cookie, request } from '@playwright/test';

const SERVICE_KEY = process.env.GUI_SERVICE_KEY ?? '';

/**
 * Where the signed-in cookie is written for the test run. A browser tab cannot
 * read the sign-in link the server prints at start, and Playwright's own
 * `request` fixture starts with an empty jar, so the setup signs in once and
 * this file is how the rest of the run gets the same session.
 */
export const STORAGE_STATE = path.join(__dirname, '..', 'auth-storage-state.json');

let cached: { baseURL: string; ctx: APIRequestContext } | null = null;

/**
 * The shared signed-in context. One sign-in per setup: each new context spends a
 * fresh one-time code and leaves the old cookie behind.
 */
export async function signedInContext(baseURL: string): Promise<APIRequestContext> {
  if (cached && cached.baseURL === baseURL) {
    return cached.ctx;
  }
  const ctx = await request.newContext({
    baseURL,
    extraHTTPHeaders: { Origin: baseURL },
  });
  if (!SERVICE_KEY) {
    throw new Error('GUI_SERVICE_KEY is not set; the Playwright setup cannot sign in');
  }
  // Minting a code changes server state, so it is a POST that carries the key.
  const codeRes = await ctx.post('/api/session/code', {
    headers: { 'X-Service-Key': SERVICE_KEY },
    data: {},
  });
  if (!codeRes.ok()) {
    await ctx.dispose();
    throw new Error(`POST /api/session/code -> ${codeRes.status()}`);
  }
  const code = (await codeRes.json()).code ?? '';
  const redeemRes = await ctx.post('/api/session/redeem', { data: { code } });
  if (!redeemRes.ok()) {
    await ctx.dispose();
    throw new Error(`POST /api/session/redeem -> ${redeemRes.status()}`);
  }
  // Leave the session where every other fixture can load it: a browser tab and
  // Playwright's own `request` both start with an empty jar otherwise.
  fs.writeFileSync(STORAGE_STATE, JSON.stringify(await ctx.storageState()));
  cached = { baseURL, ctx };
  return ctx;
}

/** The signed-in cookie, or null when the setup did not write one. */
export function readSessionCookie(): Cookie | null {
  if (!fs.existsSync(STORAGE_STATE)) return null;
  const state = JSON.parse(fs.readFileSync(STORAGE_STATE, 'utf8'));
  const cookies: Cookie[] = state.cookies ?? [];
  return cookies.find((c) => c.name === 'bwui_service') ?? null;
}
