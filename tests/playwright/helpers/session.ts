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
import { APIRequestContext, request } from '@playwright/test';

const SERVICE_KEY = process.env.GUI_SERVICE_KEY ?? '';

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
  cached = { baseURL, ctx };
  return ctx;
}
<longcat_arg_value>
