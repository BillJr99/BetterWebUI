import fs from 'fs';
import { defineConfig } from '@playwright/test';
// Replaces Playwright's `request` with one that carries the setup's session.
import './fixtures/auth';

export default defineConfig({
  testDir: './e2e',
  timeout: 180_000,
  retries: 1,
  use: {
    baseURL: process.env.BETTERWEBUI_URL ?? 'http://localhost:8080',
    // The setup's session, so a tab is signed in like a person.
    storageState: fs.existsSync(`${__dirname}/auth-storage-state.json`)
      ? `${__dirname}/auth-storage-state.json`
      : undefined,
    trace: 'on-first-retry',
  },
  globalSetup: './e2eSetup.ts',
  globalTeardown: './e2eTeardown.ts',
});
