/**
 * fixtures/auth.ts — put the setup's signed-in session in every test context.
 *
 * The global setup signs in once and writes auth-storage-state.json
 * (helpers/session.ts). Playwright's own `request` fixture starts with an empty
 * jar, so without this every direct API call is refused: a browser tab cannot
 * read the sign-in link the server prints at start. Loading the state here means
 * each spec needs no change.
 */
import fs from 'fs';
import { test as baseTest, request as baseRequest } from '@playwright/test';

const STATE = `${__dirname}/../auth-storage-state.json`;

export const test = baseTest.extend({
  request: async ({}, use) => {
    if (!fs.existsSync(STATE)) {
      await use(await baseRequest.newContext());
      return;
    }
    const ctx = await baseRequest.newContext({ storageState: STATE });
    await use(ctx);
    await ctx.dispose();
  },
});
