/**
 * session.ts — sign in to BetterWebUI before a global setup configures it.
 *
 * /api/config and /api/test/* need the session cookie (contract K). The setups
 * use a bare `request.newContext()`, which starts with an empty jar, so this
 * redeems a one-time code with the service key and returns a context that
 * carries the cookie. GUI_SERVICE_KEY comes from the runner.
 */
import { APIRequestContext, request } from '@playwright/test';

const SERVICE_KEY = process.env.GUI_SERVICE_KEY ?? '';

export async function signedInContext(baseURL: string): Promise<APIRequestContext> {
  const ctx = await request.newContext({ baseURL });
  if (!SERVICE_KEY) {
    throw new Error('GUI_SERVICE_KEY is not set; the Playwright setup cannot sign in');
  }
  const codeRes = await ctx.get('/api/session/code', {
    headers: { 'X-Service-Key': SERVICE_KEY },
  });
  if (!codeRes.ok()) {
    await ctx.dispose();
    throw new Error(`GET /api/session/code -> ${codeRes.status()}`);
  }
  const code = (await codeRes.json()).code ?? '';
  const redeemRes = await ctx.post('/api/session/redeem', { data: { code } });
  if (!redeemRes.ok()) {
    await ctx.dispose();
    throw new Error(`POST /api/session/redeem -> ${redeemRes.status()}`);
  }
  return ctx;
}
