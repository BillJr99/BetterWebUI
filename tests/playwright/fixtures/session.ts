/**
 * fixtures/session.ts — override Playwright's `request` with one that signs in,
 * and put the same session in every browser tab.
 *
 * The server gates its routes two ways: an API caller holds the service key, a
 * browser tab holds a session cookie. The built-in `request` fixture starts with
 * an empty jar, so this override redeems a code with the key and hands back a
 * context that carries the cookie. A browser tab cannot read the link the server
 * prints at start, so under BWUI_TEST_MODE=1 the same sign-in is done through the
 * test-only `/api/test/session-code`, which mints a code exactly as the start-up
 * path does. That route is 404 outside test mode.
 *
 * Specs keep writing `{ request }` and `{ page }` unchanged.
 */
import { APIRequestContext, Cookie, expect, Page, request as baseRequest, test as baseTest } from '@playwright/test';

export { APIRequestContext, Page };

const BWUI_URL = process.env.BETTERWEBUI_URL ?? 'http://localhost:8765';
const SERVICE_KEY = process.env.GUI_SERVICE_KEY ?? '';
const SESSION_COOKIE = 'bwui_service';

/** Redeem a code for a session cookie. `mint` decides where the code comes from. */
async function redeem(ctx: APIRequestContext, mint: () => Promise<string>): Promise<Cookie | null> {
  const code = await mint();
  if (!code) return null;
  const res = await ctx.post('/api/session/redeem', { data: { code } });
  if (!res.ok()) {
    throw new Error(`POST /api/session/redeem -> ${res.status()}`);
  }
  const state = await ctx.storageState();
  return state.cookies.find((c) => c.name === SESSION_COOKIE) ?? null;
}

const test = baseTest.extend<{ request: APIRequestContext }>({
  request: async ({}, use) => {
    // This context is not a browser tab, so it sends no Origin of its own; add
    // this server's own, which is what makes the session cookie count.
    const ctx = await baseRequest.newContext({
      baseURL: BWUI_URL,
      extraHTTPHeaders: { Origin: BWUI_URL },
    });
    try {
      if (SERVICE_KEY) {
        // Minting a code changes server state, so this POST carries the key.
        await redeem(ctx, async () => {
          const r = await ctx.post('/api/session/code', {
            headers: { 'X-Service-Key': SERVICE_KEY },
            data: {},
          });
          if (!r.ok()) throw new Error(`POST /api/session/code -> ${r.status()}`);
          return (await r.json()).code ?? '';
        });
      } else {
        console.log('[session] GUI_SERVICE_KEY is not set; calling without a cookie');
      }
      await use(ctx);
    } finally {
      await ctx.dispose();
    }
  },

  // A real tab signs in by opening the printed link. These tests cannot read
  // that line, so they mint a code through the test-only route and set the
  // resulting cookie in the tab themselves. Without it every spec boots a page
  // whose API calls all come back 401.
  context: async ({ context }, use) => {
    const probe = await baseRequest.newContext({ baseURL: BWUI_URL });
    try {
      const cookie = await redeem(probe, async () => {
        const r = await probe.post('/api/test/session-code', { data: {} });
        if (!r.ok()) {
          console.log(`[session] /api/test/session-code -> ${r.status()} (is BWUI_TEST_MODE=1 set?)`);
          return '';
        }
        return (await r.json()).code ?? '';
      });
      // storageState carries the cookie's own origin; addCookies needs either a
      // url or a domain, and an origin that does not match is rejected.
      if (cookie) {
        await context.addCookies([cookie]);
      }
    } finally {
      await probe.dispose();
    }
    await use(context);
  },
});

export { test, expect };
