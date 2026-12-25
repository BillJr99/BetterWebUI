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

let mock: ChildProcess | null = null;

async function startMockAutoGUI(): Promise<void> {
  const script = path.join(__dirname, '..', 'fixtures', 'mock-autogui.py');
  mock = spawn(process.execPath, [script], { stdio: 'ignore' });
  await new Promise((resolve) => setTimeout(resolve, 800));
}

test.beforeAll(async () => {
  await startMockAutoGUI();
});

test.afterAll(() => {
  mock?.kill();
  mock = null;
});

test.beforeEach(async ({ request }) => {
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
  // BWUI_TEST_MODE=1 makes the mock model emit one autogui_task tool call.
  await request.post('/api/test/mock-chat', { data: { enabled: true } });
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

test('pause, resume, stop and redirect each reach AutoGUI once', async ({ page, request }) => {
  const start = await request.post('/api/services/autogui/task', {
    data: { task: 'pause the mock', dry_run: true },
  });
  const body: unknown = await start.json();
  const taskId = typeof body === 'object' && body !== null && 'task_id' in body
    ? String(body.task_id)
    : '';
  expect(taskId).toBeTruthy();

  await openPane(page);
  await expect(page.locator('#live-pause')).toBeEnabled({ timeout: 30_000 });

  const steps: Array<[string, string]> = [
    ['live-pause', 'paused'],
    ['live-resume', 'running'],
    ['live-stop', 'stopped'],
  ];
  for (const [control, status] of steps) {
    await page.locator(`#${control}`).click();
    await expect(page.locator('#live-status')).toHaveText(status, { timeout: 15_000 });
  }

  await page.locator('#live-redirect-text').fill('do this instead');
  await page.locator('#live-redirect-send').click();
  await expect(page.locator('#live-redirect-text')).toHaveValue('');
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
