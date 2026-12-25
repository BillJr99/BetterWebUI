/**
 * localSetup.ts — global setup for the local (no-Docker) test run.
 *
 * Services are already started by scripts/run-e2e-local.sh before Playwright
 * is invoked, so this setup only needs to wait for readiness and optionally
 * configure BetterWebUI if environment variables are provided.
 *
 * The shell script sets: BETTERWEBUI_URL, OPENWEBUI_BASE_URL,
 * OPENWEBUI_API_KEY, DEFAULT_MODEL.
 */
import { APIRequestContext, request } from '@playwright/test';
import { signedInContext } from './helpers/session';

const BWUI_URL    = process.env.BETTERWEBUI_URL   ?? 'http://localhost:8765';
// OPENWEBUI_DOCKER_URL is the URL BetterWebUI (possibly inside Docker) should
// use to reach OpenWebUI. Falls back to OPENWEBUI_BASE_URL if not set.
const OW_URL      = process.env.OPENWEBUI_DOCKER_URL ?? process.env.OPENWEBUI_BASE_URL ?? '';
const OW_KEY      = process.env.OPENWEBUI_API_KEY  ?? '';
const MODEL       = process.env.DEFAULT_MODEL      ?? process.env.OPENWEBUI_MODEL ?? '';


/**
 * Poll a URL. `ctx` carries the session cookie when the route needs one; pass
 * nothing and the probe starts with an empty jar.
 */
async function waitForUrl(
  name: string,
  url: string,
  maxRetries = 45,
  intervalMs = 2000,
  ctx?: APIRequestContext,
) {
  const own = ctx ?? (await request.newContext());
  let lastStatus = 0;
  for (let i = 0; i < maxRetries; i++) {
    try {
      const r = await own.get(url, { timeout: 3000 });
      lastStatus = r.status();
      if (r.ok()) { console.log(`  ✓ ${name}`); if (!ctx) await own.dispose(); return; }
    } catch {}
    await new Promise(r => setTimeout(r, intervalMs));
  }
  if (!ctx) await own.dispose();
  throw new Error(`Timed out waiting for ${name} at ${url} (last status ${lastStatus})`);
}

export default async function globalSetup() {
  // BetterWebUI's /api/health needs the session cookie (contract K), so sign in
  // first and probe it through that context.
  const ctx = await signedInContext(BWUI_URL);
  console.log('Waiting for local services…');
  await Promise.all([
    waitForUrl('BetterWebUI',      `${BWUI_URL}/api/health`, 45, 2000, ctx),
    waitForUrl('CLK',              'http://localhost:8001/api/healthz'),
    waitForUrl('AutoGUI',          'http://localhost:8002/api/healthz'),
    waitForUrl('OSScreenObserver', 'http://localhost:5001/api/healthz'),
  ]);

  // Configure BetterWebUI if the shell script provided credentials.
  if (OW_URL && OW_KEY) {
    const payload: Record<string, unknown> = { base_url: OW_URL, api_key: OW_KEY, onboarding_done: true };
    if (MODEL) payload.default_model = MODEL;
    const r = await ctx.post('/api/config', { data: payload });
    if (r.ok()) {
      console.log('  ✓ BetterWebUI configured');
    } else {
      console.warn('  Warning: failed to configure BetterWebUI (will use existing config)');
    }
  }

  // When BWUI_MOCK_CHAT=1, enable the server-side chat mock so all UI tests
  // return instantly without waiting for a real model. The e2e suite doesn't
  // set this flag, so it continues to use the real model.
  if (process.env.BWUI_MOCK_CHAT === '1') {
    const r = await ctx.post('/api/test/mock-chat', { data: { enabled: true } });
    if (r.ok()) {
      console.log('  ✓ BetterWebUI chat mock enabled (BWUI_MOCK_CHAT=1)');
    } else {
      console.warn(`  Warning: failed to enable chat mock (${r.status()}) — tests will use real model`);
    }
  }

  await ctx.dispose();
}
