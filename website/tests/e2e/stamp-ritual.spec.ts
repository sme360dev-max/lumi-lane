import { expect, test } from '@playwright/test';

const CARD = {
  registrationId: '0b6a2d5e-8a51-4c7e-9a43-6c9f0b1f2e3d',
  code: 'LL3F09A1C2B7',
  name: 'Sample Member',
  stamps: 2,
  stampsRequired: 8,
  rewardsAvailable: 0,
  rewardTitle: 'One coffee on us',
  bonusNow: null,
  active: true,
};

test('creates a card on the server, retains its barcode after reload, and omits the stamp demos', async ({ page }) => {
  const cors = { 'access-control-allow-origin': '*' };
  await page.route('**/api/loyalty/register/', (route) =>
    route.fulfill({ status: 201, json: { card: CARD }, headers: cors }),
  );
  await page.route('**/api/loyalty/card/', (route) => route.fulfill({ json: { card: CARD }, headers: cors }));
  await page.route('**/api/loyalty/', (route) => route.fulfill({ status: 404, json: {}, headers: cors }));
  await page.goto('/loyalty/');
  const main = page.getByRole('main');
  await expect(main.getByRole('heading', { level: 1, name: 'Lumi Lane Coffee Club' })).toBeVisible();
  await main.getByRole('link', { name: 'Sign up for Coffee Club' }).click();
  await expect(page).toHaveURL(/#join-club$/);
  const form = main.locator('#join-club');
  await expect(form).toBeFocused();
  await expect(form.getByRole('button', { name: 'Create my card' })).toBeDisabled();
  await form.getByLabel('Full name').fill('Sample Member');
  const wallet = form.getByRole('button', { name: 'Add to Apple Wallet' });
  await expect(wallet).toHaveCount(0);
  await form.getByLabel('Email address').fill('member@example.com');
  await form.getByLabel('Phone number').fill('0412 345 678');
  await form.getByRole('button', { name: 'Create my card' }).click();
  await expect(wallet).toBeVisible();
  const code = form.getByText(/^LL[0-9A-F]{10}$/);
  await expect(code).toBeVisible();
  const memberCode = await code.innerText();
  await expect(form.getByRole('img', { name: 'Device card barcode' }).locator('rect').first()).toBeVisible();
  await page.reload();
  await expect(form.getByText(memberCode, { exact: true })).toBeVisible();
  await expect(form.getByText('Sample Member', { exact: true })).toBeVisible();
  await expect(main.getByRole('heading', { name: 'Try it yourself' })).toHaveCount(0);
  await expect(main.getByRole('region', { name: 'How it would work' })).toHaveCount(0);
});
