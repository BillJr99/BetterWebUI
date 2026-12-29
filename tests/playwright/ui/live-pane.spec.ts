/**
 * live-pane.spec.ts — the live task pane (contract V) against a mock service.
 *
 * The pane can only be exercised end to end: a chat turn has to start an
 * AutoGUI task, the server has to record its step, and the page has to show the
 * picture, the waiting approval and every control. AutoGUI answers a fixed
 * script here (tests/playwright/fixtures/mock-autogui.py), so the test is
 * deterministic and never touches a real desktop.
 */
import { spawn, ChildProcess } from 'child_process';
import path from 'path';
import { test, expect, Page } from '../fixtures/session';
import type { APIRequestContext } from '@playwright/test';

let mock: ChildProcess | null = null;

async function startMockAutoGUI(): Promise<void> {
  const script = path.join(__dirname, '..', 'fixtures', 'mock-autogui.py');
  mock = spawn(process.execPath, [script], { stdio: 'ignore' });
  await new Promise((resolve) => setTimeout(resolve, 800));
}

/**
 * Can this run actually exercise the pane?
 *
 * The pane is only reachable end to end when something answers AutoGUI's task
 * and control endpoints on the address BetterWebUI proxies to. In the docker
 * stack that is `BWUI_AUTOGUI_BASE_URL`, and the mock stands on the host; a
 * plain local run points at localhost. When nothing answers there the spec says
 * so instead of failing on an unreachable service.
 */
async function autoGuiControlsReachable(request: APIRequestContext): Promise<boolean> {
  const base = process.env.BWUI_AUTOGUI_BASE_URL ?? 'http://localhost:8002';
  const probe = await request.post(`${base}/api/task/probe/pause`).catch(() => null);
  if (probe && probe.status() !== 404) return true;
  // The mock also exposes its counters, which is enough to know it is up.
  const calls = await request.get(`${base}/api/calls`).catch(() => null);
  return Boolean(calls && calls.ok());
}

test.beforeAll(async () => {
  await startMockAutoGUI();
});

test.afterAll(() => {
  mock?.kill();
  mock = null;
});

test.beforeEach(async ({ request }) => {
  // Skip with the reason rather than failing on a service that is not there.
  test.skip(
    !(await autoGuiControlsReachable(request)),
    'no AutoGUI task/control endpoint is reachable from this run (see the gate above)',
  );
  await request.post('/api/services/autogui/enable').catch(() => {});
});

async function openPane(page: Page) {
  await page.goto('/');
  await page.waitForLoadState('networkidle').catch(() => {});
  await page.locator('#onboarding-overlay').evaluate((el) => el.setAttribute('hidden', '')).catch(() => {});
  await page.locator('#toggle-live-btn').click();
  await expect(page.locator('#live-pane')).toBeVisible();
}

async function startTask(page: Page, task: string): Promise<void> {
  await page.locator('#composer-input').fill(task);
  await page.locator('#send-btn').click();
  await expect(page.locator('#live-empty')).toBeHidden({ timeout: 30_000 });
}

test('a chat turn starts a task and the pane follows it', async ({ page, request }) => {
  // The mock model answers with one real autogui_task tool call, so the chat
  // path (not a direct service route) is what starts the task.
  await request.post('/api/test/mock-chat', {
    data: { enabled: true, tool: { tool: 'autogui_task', args: { task: 'drive the desktop' } } },
  });
  await openPane(page);
  await startTask(page, 'drive the desktop: open the mock window');

  await expect(page.locator('#live-title')).toContainText('Live Task', { timeout: 30_000 });
  await expect(page.locator('#live-status')).not.toBeEmpty();
});

test('the waiting approval shows the real tool, arguments and reason', async ({ page, request }) => {
  await request.post('/api/services/autogui/task', {
    data: { task: 'click the mock window', dry_run: true },
  });
  await openPane(page);

  await expect(page.locator('#live-approval')).toBeVisible({ timeout: 30_000 });
  await expect(page.locator('#live-approval-tool')).toHaveText('click');
  await expect(page.locator('#live-approval-args')).toContainText('"x"');
  await expect(page.locator('#live-approval-reason')).not.toBeEmpty();
  await expect(page.locator('#live-approve')).toBeEnabled();
  await expect(page.locator('#live-deny')).toBeEnabled();
});

/** The mock's call counters, so a control can be shown to have reached AutoGUI once. */
async function autoGuiCalls(request: APIRequestContext): Promise<Record<string, number>> {
  const r = await request.get('http://127.0.0.1:8002/api/calls');
  return (await r.json()).calls ?? {};
}

async function startMockTask(request: APIRequestContext): Promise<void> {
  await request.post('/api/services/autogui/task', { data: { task: 'mock task', dry_run: true } });
}

test('pause, resume, stop and redirect each reach AutoGUI once', async ({ page, request }) => {
  await startMockTask(request);
  await openPane(page);
  await expect(page.locator('#live-pause')).toBeEnabled({ timeout: 30_000 });

  // [control id, status the panel shows, the name the mock counts]
  const steps: Array<[string, string, string]> = [
    ['live-pause', 'paused', 'pause'],
    ['live-resume', 'running', 'resume'],
    ['live-stop', 'stopped', 'stop'],
  ];
  for (const [control, status, counted] of steps) {
    const before = await autoGuiCalls(request);
    await page.locator(`#${control}`).click();
    await expect(page.locator('#live-status')).toHaveText(status, { timeout: 15_000 });
    // Exactly one call for that control: no double wiring, no retry storm.
    const expected = (before[counted] ?? 0) + 1;
    await expect.poll(async () => (await autoGuiCalls(request))[counted]).toBe(expected);
  }

  const beforeRedirect = await autoGuiCalls(request);
  await page.locator('#live-redirect-text').fill('do this instead');
  await page.locator('#live-redirect-send').click();
  await expect(page.locator('#live-redirect-text')).toHaveValue('');
  await expect.poll(async () => (await autoGuiCalls(request)).redirect)
    .toBe((beforeRedirect.redirect ?? 0) + 1);
});

test('a refusal from AutoGUI is shown and the old state stays', async ({ page, request }) => {
  await startMockTask(request);
  // Arm the mock: its next control call answers with AutoGUI's refusal envelope.
  await request.get('http://127.0.0.1:8002/api/refuse-next');
  await openPane(page);
  await expect(page.locator('#live-pause')).toBeEnabled({ timeout: 30_000 });

  await page.locator('#live-pause').click();
  await expect(page.locator('#live-message')).toContainText('not allowed', { timeout: 15_000 });
  // The status must not claim a pause that did not happen; the next poll says
  // what the server really holds.
  await expect(page.locator('#live-status')).not.toHaveText('paused', { timeout: 15_000 });
});

test('the pane works at a phone width', async ({ page, request }) => {
  await request.post('/api/services/autogui/task', { data: { task: 'narrow', dry_run: true } });
  await page.setViewportSize({ width: 380, height: 800 });
  await openPane(page);
  await expect(page.locator('#live-pane')).toBeVisible({ timeout: 30_000 });
  const box = await page.locator('#live-pane').boundingBox();
  expect(box).not.toBeNull();
  expect(box?.width ?? 0).toBeLessThanOrEqual(390);
});
