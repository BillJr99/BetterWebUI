/**
 * fixtures/session.ts — override Playwright's `request` with one that signs in.
 *
 * The built-in `request` fixture starts with an empty cookie jar, so every
 * /api/ call would be 401 once the server gates its routes. This override
 * takes the one-time code with the service key (the same call
 * scripts/new_session_url.py makes), redeems it, and hands back a context whose
 * jar holds the session. Specs keep writing `{ request }` unchanged.
 */
import { APIRequestContext, expect, Page, request as baseRequest, test as baseTest } from '@playwright/test';

export { APIRequestContext, Page };

const BWUI_URL = process.env.BETTERWEBUI_URL ?? 'http://localhost:8765';
const SERVICE_KEY = process.env.GUI_SERVICE_KEY ?? '';

const test = baseTest.extend<{ request: APIRequestContext }>({
  request: async ({}, use) => {
    // This context is not a browser tab, so it sends no Origin of its own; add
    // this server's own, which is what makes the session cookie count.
    const ctx = await baseRequest.newContext({
      baseURL: BWUI_URL,
      extraHTTPHeaders: { Origin: BWUI_URL },
    });
    if (SERVICE_KEY) {
      // Minting a code changes server state, so it is a POST that carries the key.
      const codeRes = await ctx.post('/api/session/code', {
        headers: { 'X-Service-Key': SERVICE_KEY },
        data: {},
      });
      if (codeRes.ok()) {
        const code = (await codeRes.json()).code ?? '';
        const redeemRes = await ctx.post('/api/session/redeem', { data: { code } });
        if (!redeemRes.ok()) {
          await ctx.dispose();
          throw new Error(`POST /api/session/redeem -> ${redeemRes.status()}`);
        }
      } else {
        console.log(`[session] /api/session/code -> ${codeRes.status()}; calling without a cookie`);
      }
    } else {
      console.log('[session] GUI_SERVICE_KEY is not set; calling without a cookie');
    }
    await use(ctx);
    await ctx.dispose();
  },
});

export { test, expect };
