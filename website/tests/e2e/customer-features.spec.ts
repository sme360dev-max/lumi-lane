import { expect, test, type Page } from '@playwright/test';
import { MENU } from '../../src/data/menu';

const bag = (page: Page) => page.getByRole('button', { name: /^Shopping bag,/ });
const drawer = (page: Page) => page.getByRole('dialog', { name: 'Shopping bag' });
const item = (page: Page, id: string) => page.locator(`.menu-spread [data-item="${id}"]`);
const sheet = (page: Page) => page.getByTestId('item-sheet');
const chapter = (page: Page, label: string) =>
  page.getByRole('navigation', { name: 'Menu categories' }).getByRole('button', { name: label, exact: true });
const subtotal = (page: Page) => drawer(page).getByLabel('Subtotal in Australian dollars');
const cors = { 'access-control-allow-origin': '*' };
const ACCOUNT = {
  customer: { name: 'Sam Lee', email: 'sam@example.com', phone: '' },
  card: null,
  orders: [],
};

test.beforeEach(async ({ page }) => {
  await page.route('**/api/menu/', (route) => route.fulfill({ json: { categories: MENU } }));
});

test('loyalty and header account access work without nav overlap', async ({ page }) => {
  await page.goto('/');
  const nav = page.getByRole('navigation', { name: 'Primary' });
  await nav.getByRole('link', { name: 'Loyalty' }).click();
  await expect(page).toHaveURL(/\/loyalty\/$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Lumi Lane Coffee Club' })).toBeVisible();
  for (const link of ['Login', 'Sign Up']) {
    await expect(page.getByRole('navigation', { name: 'Account' }).getByRole('link', { name: link })).toBeVisible();
  }
  const overlap = await page.evaluate(() => {
    const overlaps = (elements: Element[]) =>
      elements.some((element, index) => {
        const a = element.getBoundingClientRect();
        return (
          a.left < 0 ||
          a.right > innerWidth ||
          elements.slice(index + 1).some((other) => {
            const b = other.getBoundingClientRect();
            return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
          })
        );
      });
    return (
      overlaps([...document.querySelectorAll('[aria-label="Primary"] a, [aria-label="Primary"] button')]) ||
      overlaps([
        ...document.querySelectorAll(
          'body > header > a, header [aria-label^="Shopping bag,"], [aria-label="Account"] a',
        ),
      ]) ||
      document.documentElement.scrollWidth > innerWidth
    );
  });
  expect(overlap).toBe(false);
  const account = page.getByRole('navigation', { name: 'Account' });
  await account.getByRole('link', { name: 'Login' }).click();
  await expect(page).toHaveURL(/\/login\/$/);
  await account.getByRole('link', { name: 'Sign Up' }).click();
  await expect(page).toHaveURL(/\/signup\/$/);
});

test('login validates, toggles password visibility and reports a wrong password', async ({ page }) => {
  await page.route('**/api/account/login/', (route) =>
    route.fulfill({ status: 400, json: { error: 'That email and password do not match an account.' }, headers: cors }),
  );
  await page.goto('/login/');
  const main = page.getByRole('main');
  const email = main.getByLabel('Email', { exact: true });
  const password = main.getByLabel('Password', { exact: true });
  const login = main.getByRole('button', { name: 'Login' });
  await login.click();
  await expect(email).toBeFocused();
  await expect(email).toHaveAccessibleDescription('Enter a valid email address.');
  await expect(password).toHaveAccessibleDescription('Enter a password.');
  await email.fill('sam@example.com');
  await password.fill('local-preview');
  await main.getByRole('button', { name: 'Show password', exact: true }).click();
  await expect(password).toHaveAttribute('type', 'text');
  await main.getByRole('button', { name: 'Hide password', exact: true }).click();
  await expect(password).toHaveAttribute('type', 'password');
  await login.click();
  await expect(main.getByRole('status')).toHaveText('That email and password do not match an account.');
  await expect(password).toHaveValue('');
  await main.getByRole('link', { name: 'Sign Up' }).click();
  await expect(page).toHaveURL(/\/signup\/$/);
});

test('sign up validates, creates the account and opens My account', async ({ page }) => {
  await page.route('**/api/account/register/', (route) =>
    route.fulfill({ status: 201, json: { token: 'test-token', ...ACCOUNT }, headers: cors }),
  );
  await page.route('**/api/account/me/', (route) => route.fulfill({ json: ACCOUNT, headers: cors }));
  await page.route('**/api/account/logout/', (route) => route.fulfill({ json: {}, headers: cors }));
  await page.goto('/signup/');
  const main = page.getByRole('main');
  const name = main.getByLabel('Full name', { exact: true });
  const confirmation = main.getByLabel('Confirm password', { exact: true });
  const create = main.getByRole('button', { name: 'Create Account' });
  await create.click();
  await expect(name).toBeFocused();
  await expect(name).toHaveAccessibleDescription('Enter your full name.');
  await name.fill('Sam Lee');
  await main.getByLabel('Email', { exact: true }).fill('sam@example.com');
  await main.getByLabel('Password', { exact: true }).fill('local-preview');
  await confirmation.fill('different');
  await create.click();
  await expect(confirmation).toBeFocused();
  await expect(confirmation).toHaveAccessibleDescription('The passwords must match.');
  await main.getByRole('button', { name: 'Show password confirmation' }).click();
  await expect(confirmation).toHaveAttribute('type', 'text');
  await confirmation.fill('local-preview');
  await create.click();
  await expect(page).toHaveURL(/\/account\/$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Hello, Sam.' })).toBeVisible();
  await expect(page.getByText('a Coffee Club card yet', { exact: false })).toBeVisible();
  const account = page.getByRole('navigation', { name: 'Account' });
  await expect(account.getByRole('link', { name: 'My account' })).toBeVisible();
  await page.getByRole('button', { name: 'Log out' }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(account.getByRole('link', { name: 'Login' })).toBeVisible();
});

test('cart and menu synchronize and persist through navigation and reload', async ({ page }) => {
  await page.goto('/menu/#brunch');
  const breakfast = item(page, 'brunch-lumi-breakfast');
  await breakfast.getByRole('button', { name: 'Add Lumi Breakfast to your order' }).click();
  await breakfast.getByTestId('open-brunch-lumi-breakfast').click();
  await sheet(page).getByRole('button', { name: 'Increase quantity of Lumi Breakfast' }).click();
  await expect(sheet(page).getByLabel('Lumi Breakfast quantity')).toHaveText('2');
  await page.keyboard.press('Escape');
  await chapter(page, 'Coffee & Drinks').click();
  await expect(breakfast).toBeHidden();
  await chapter(page, 'Brunch').click();
  await expect(breakfast.getByRole('button', { name: 'Add Lumi Breakfast to your order (2 in your order)' })).toBeVisible();
  await bag(page).click();
  await expect(subtotal(page)).toHaveText('$51.80 AUD');
  await drawer(page).getByRole('button', { name: 'Decrease quantity of Lumi Breakfast' }).click();
  await expect(subtotal(page)).toHaveText('$25.90 AUD');
  await drawer(page).getByRole('button', { name: 'Checkout', exact: true }).click();
  const checkout = page.getByRole('dialog', { name: 'Checkout' });
  await expect(checkout.getByRole('heading', { name: 'Checkout' })).toBeFocused();
  await expect(checkout.getByRole('button', { name: 'Place order · $25.90' })).toBeVisible();
  await expect(checkout.getByText('Pay at the counter when you collect.', { exact: false })).toBeVisible();
  await checkout.getByRole('button', { name: 'Back to bag' }).click();
  await drawer(page).getByRole('button', { name: 'Continue Shopping' }).click();
  await expect(breakfast.getByRole('button', { name: 'Add Lumi Breakfast to your order (1 in your order)' })).toBeVisible();
  await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'About' }).click();
  await expect(page).toHaveURL(/\/about\/$/);
  await expect(bag(page)).toHaveAccessibleName('Shopping bag, 1 item');
  await page.reload();
  await expect(bag(page)).toHaveAccessibleName('Shopping bag, 1 item');
  await bag(page).click();
  await drawer(page).getByRole('button', { name: 'Remove Lumi Breakfast' }).click();
  await expect(drawer(page).getByText('Your bag is empty.')).toBeVisible();
  await drawer(page).getByRole('link', { name: 'Continue Shopping' }).click();
  await expect(page).toHaveURL(/\/menu\/$/);
  await chapter(page, 'Brunch').click();
  await expect(breakfast.getByRole('button', { name: 'Add Lumi Breakfast to your order', exact: true })).toBeEnabled();
});

test('adds only selected menu variants at their published prices', async ({ page }) => {
  await page.goto('/menu/#acai');
  await item(page, 'acai-lumi').getByRole('button', { name: 'Choose an option for Lumi' }).click();
  const acai = sheet(page);
  const size = acai.getByRole('combobox');
  await expect(acai.getByRole('button', { name: 'Add Lumi', exact: true })).toBeDisabled();
  await size.selectOption({ label: 'Takeaway · Small · $16.90' });
  await acai.getByRole('button', { name: 'Add Lumi, Takeaway · Small' }).click();
  await size.selectOption({ label: 'Takeaway · Large · $20.40' });
  await acai.getByRole('button', { name: 'Add Lumi, Takeaway · Large' }).click();
  await page.keyboard.press('Escape');
  await page.goto('/menu/?item=bar-pikes-traditional-riesling');
  const wine = sheet(page);
  await wine.getByRole('combobox').selectOption({ label: 'Bottle · $46.00' });
  await wine.getByRole('button', { name: /Add Pikes.*Bottle/ }).click();
  await page.goto('/menu/?item=bar-the-lane-lois-blanc-de-blancs-200ml');
  await expect(sheet(page).getByRole('option', { name: /Bottle/ })).toHaveCount(0);
  await page.keyboard.press('Escape');
  await bag(page).click();
  await expect(drawer(page).getByText('Takeaway · Small', { exact: true })).toBeVisible();
  await expect(drawer(page).getByText('Takeaway · Large', { exact: true })).toBeVisible();
  await expect(drawer(page).getByText('Bottle', { exact: true })).toBeVisible();
  await expect(subtotal(page)).toHaveText('$83.30 AUD');
});

test('left drawer traps and restores focus without changing route or page scroll', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/menu/');
  await page.evaluate(() => scrollTo(0, 400));
  await bag(page).click();
  const close = drawer(page).getByRole('button', { name: 'Close shopping bag' });
  const keepShopping = drawer(page).getByRole('button', { name: 'Continue Shopping' });
  await expect(close).toBeFocused();
  const bounds = await drawer(page).boundingBox();
  expect(bounds?.x).toBe(0);
  await page.keyboard.press('Shift+Tab');
  await expect(keepShopping).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(close).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(drawer(page)).toBeHidden();
  await expect(bag(page)).toBeFocused();
  await expect(page).toHaveURL(/\/menu\/$/);
  expect(await page.evaluate(() => scrollY)).toBe(400);
  if (bounds && bounds.width < page.viewportSize()!.width) {
    await bag(page).click();
    await page.mouse.click(bounds.width + 20, 20);
    await expect(drawer(page)).toBeHidden();
    await expect(bag(page)).toBeFocused();
  }
});

test('an existing live menu refresh updates cart prices and removes unavailable items', async ({ page }) => {
  test.skip(!process.env.NEXT_PUBLIC_API_BASE_URL, 'Requires the existing menu URL in the test export.');
  const updated = structuredClone(MENU);
  const column = updated[0]?.columns[0];
  if (column?.kind !== 'list' || column.items[0]?.kind !== 'std') throw new Error('Expected the brunch snapshot');
  column.items[0].price = '$26.9';
  column.items[0].priceCents = 2690;
  column.items.splice(1, 1);

  let release = () => {};
  const hold = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/api/menu/', async (route) => {
    await hold;
    await route.fulfill({ json: { categories: updated } });
  });
  await page.goto('/menu/#brunch');
  await item(page, 'brunch-lumi-breakfast').getByRole('button', { name: 'Add Lumi Breakfast to your order' }).click();
  await item(page, 'brunch-omelette-lane').getByRole('button', { name: 'Add Omelette Lane to your order' }).click();
  await bag(page).click();
  await expect(subtotal(page)).toHaveText('$47.80 AUD');
  release();
  await expect(subtotal(page)).toHaveText('$26.90 AUD');
  await expect(drawer(page).getByText('Omelette Lane', { exact: true })).toHaveCount(0);
});

test('homepage hero continues to animate', async ({ page }) => {
  await page.goto('/');
  const dish = page.locator('.hero-dish').first();
  await expect.poll(() => dish.evaluate((image) => image.style.transform)).not.toBe('');
  const before = await dish.evaluate((image) => image.style.transform);
  await expect.poll(() => dish.evaluate((image) => image.style.transform)).not.toBe(before);
});

test('checkout places a pickup order and empties the bag', async ({ page }) => {
  let sent: { lines?: { key: string; quantity: number }[]; pickupAt?: string } = {};
  await page.route('**/api/orders/', async (route) => {
    sent = route.request().postDataJSON();
    await route.fulfill({
      status: 201,
      headers: cors,
      json: {
        order: {
          number: '#1001',
          status: 'new',
          statusLabel: 'New',
          pickupAt: '2026-12-01T10:00:00+10:30',
          pickupLabel: 'Tuesday 1 December, 10:00 AM',
          totalCents: 2590,
          lines: [{ name: 'Lumi Breakfast', variant: '', quantity: 1, lineCents: 2590 }],
        },
      },
    });
  });
  await page.goto('/menu/#brunch');
  await item(page, 'brunch-lumi-breakfast').getByRole('button', { name: 'Add Lumi Breakfast to your order' }).click();
  await bag(page).click();
  await drawer(page).getByRole('button', { name: 'Checkout', exact: true }).click();
  const checkout = page.getByRole('dialog', { name: 'Checkout' });
  await checkout.getByRole('button', { name: 'Place order · $25.90' }).click();
  await expect(checkout.getByLabel('Name')).toHaveAccessibleDescription('Please tell us your name.');
  await checkout.getByLabel('Name').fill('Sam Lee');
  await checkout.getByLabel('Email').fill('sam@example.com');
  await checkout.getByLabel('Phone').fill('0412 345 678');
  await checkout.getByRole('button', { name: 'Place order · $25.90' }).click();
  const done = page.getByRole('dialog', { name: 'Order placed' });
  await expect(done.getByText('Thank you. Order #1001 is in.')).toBeVisible();
  expect(sent.lines).toEqual([{ key: JSON.stringify(['brunch-lumi-breakfast', 'standard']), quantity: 1 }]);
  expect(sent.pickupAt).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
  await done.getByRole('button', { name: 'Done' }).click();
  await expect(bag(page)).toHaveAccessibleName('Shopping bag, 0 items');
});
