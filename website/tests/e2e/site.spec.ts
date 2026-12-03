import { expect, test, type Page } from '@playwright/test';
import { ABOUT, BOOK, HERO, MENU_PAGE, NEWS_PAGE, VISIT } from '../../src/data/content';
import { MENU } from '../../src/data/menu';
import { LOYALTY, NEWS } from '../../src/data/siteContent';

// Headings come from the content snapshot, so a wording change in the admin does not break the tests.
const ROUTES = [
  { path: '/', heading: HERO.dishes[0].lines[0] },
  { path: '/menu/', heading: MENU_PAGE.title },
  { path: '/about/', heading: ABOUT.title.join(' ') },
  { path: '/visit/', heading: VISIT.title },
  { path: '/book/', heading: BOOK.title },
  { path: '/news/', heading: NEWS_PAGE.title },
];

/** Fails the test on any console error or uncaught page error. */
function watchConsole(page: Page) {
  const errors: string[] = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  return errors;
}

// Menu, news and rewards load live from Django; answer with the built-in snapshots so these
// tests never depend on a running backend (or log a failed request as a console error).
test.beforeEach(async ({ page }) => {
  const cors = { 'access-control-allow-origin': '*' };
  await page.route('**/api/menu/', (route) => route.fulfill({ json: { categories: MENU }, headers: cors }));
  await page.route('**/api/news/', (route) => route.fulfill({ json: { news: NEWS }, headers: cors }));
  await page.route('**/api/loyalty/', (route) => route.fulfill({ json: { loyalty: LOYALTY }, headers: cors }));
});

const noHorizontalOverflow = async (page: Page) =>
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth),
  ).toBeLessThanOrEqual(0);

for (const r of ROUTES) {
  test(`direct load ${r.path}: heading, no overflow, no console errors`, async ({ page }) => {
    const errors = watchConsole(page);
    const res = await page.goto(r.path);
    expect(res?.status()).toBe(200);
    await expect(page.getByRole('heading', { level: 1, name: r.heading })).toBeVisible();
    await expect(page.getByRole('navigation', { name: 'Primary' })).toBeVisible();
    await noHorizontalOverflow(page);
    await page.reload();
    await expect(page.getByRole('heading', { level: 1, name: r.heading })).toBeVisible();
    expect(errors).toEqual([]);
  });
}

test('primary navigation, active state, back/forward', async ({ page }) => {
  await page.goto('/');
  const nav = page.getByRole('navigation', { name: 'Primary' });
  await nav.getByRole('link', { name: 'About' }).click();
  await expect(page).toHaveURL(/\/about\/$/);
  await expect(nav.getByRole('link', { name: 'About' })).toHaveAttribute('aria-current', 'page');
  await nav.getByRole('link', { name: 'Visit Us' }).click();
  await expect(page).toHaveURL(/\/visit\/$/);
  await nav.getByRole('button', { name: 'Menu' }).click();
  await expect(page).toHaveURL(/\/menu\/$/);
  await nav.getByRole('link', { name: 'Book a Table' }).click();
  await expect(page).toHaveURL(/\/book\/$/);
  await page.goBack();
  await expect(page).toHaveURL(/\/menu\/$/);
  await page.goBack();
  await expect(page).toHaveURL(/\/visit\/$/);
  await page.goForward();
  await expect(page).toHaveURL(/\/menu\/$/);
  await page.getByRole('link', { name: 'Lumi Lane, home' }).click();
  await expect(page).toHaveURL(/\/$/);
});

const chapter = (page: Page, label: string) =>
  page.getByRole('navigation', { name: 'Menu categories' }).getByRole('button', { name: label, exact: true });

/** Opens the book at a tab and pages forward until the tab ends, collecting every item shown. */
async function readTab(page: Page, categoryId: string, label: string) {
  await chapter(page, label).click();
  await expect(chapter(page, label)).toHaveAttribute('aria-current', 'true');
  const seen = new Map<string, string>();
  for (let guard = 0; guard < 40; guard++) {
    for (const el of await page.locator(`.menu-spread [data-category="${categoryId}"]`).all()) {
      const id = (await el.getAttribute('data-item'))!;
      const price = el.locator('[data-price]');
      seen.set(id, (await price.count()) ? ((await price.textContent()) ?? '').replace(/\s+/g, ' ').trim() : '');
    }
    const next = page.getByTestId('menu-next');
    if (await next.isDisabled()) break;
    const position = await page.getByTestId('menu-position').textContent();
    await next.click();
    await expect(page.getByTestId('menu-position')).not.toHaveText(position ?? '');
    const shown = await page.locator('.menu-spread [data-category]').evaluateAll((els) =>
      els.map((e) => (e as HTMLElement).dataset.category),
    );
    if (shown.length && !shown.includes(categoryId)) break;
  }
  return seen;
}

test('the menu book shows every item of every tab, with its printed price', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/menu/');
  await expect(page.getByTestId('menu-cover')).toBeVisible();
  for (const cat of MENU) {
    const items = cat.columns.flatMap((c) => (c.kind === 'list' ? c.items : []));
    const seen = await readTab(page, cat.id, cat.label);
    expect([...seen.keys()].sort(), cat.label).toEqual(items.map((i) => i.id).sort());
    expect(seen.size, `${cat.label} item count`).toBe(items.length);
    for (const it of items) if (it.kind === 'std') expect(seen.get(it.id), it.id).toBe(it.price);
  }
  await expect(page).toHaveURL(/#bar$/);
});

test('wine rows show both the glass and the bottle price', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const wines = MENU.flatMap((c) =>
    c.columns.flatMap((col) => (col.kind === 'list' ? col.items.filter((i) => i.kind === 'wine') : [])),
  );
  const both = wines.find((w) => w.kind === 'wine' && w.glass !== '-' && w.bottle !== '-');
  if (!both || both.kind !== 'wine') throw new Error('Expected a wine sold by the glass and by the bottle');
  await page.goto(`/menu/?q=${encodeURIComponent(both.name)}`);
  const row = page.locator(`[data-item="${both.id}"]`);
  await expect(row.locator('[data-price]')).toHaveText(`Glass: ${both.glass}Bottle: ${both.bottle}`);
  await expect(row).toContainText(both.region);
  await page.locator(`[data-testid="open-${both.id}"]`).click();
  const sheet = page.getByTestId('item-sheet');
  await expect(sheet.getByText('By the glass')).toBeVisible();
  await expect(sheet.getByText('By the bottle')).toBeVisible();
  await expect(sheet).toContainText(both.glass);
  await expect(sheet).toContainText(both.bottle);
});

test('menu search finds names and descriptions, and shows an empty state', async ({ page }) => {
  await page.goto('/menu/');
  const all = MENU.flatMap((c) => c.columns.flatMap((col) => (col.kind === 'list' ? col.items : [])));
  const expected = all.filter((i) =>
    `${i.name} ${'description' in i ? (i.description ?? '') : ''}`.toLowerCase().includes('eggs'),
  );
  await page.getByTestId('menu-search').fill('eggs');
  await expect(page.getByTestId('menu-count')).toHaveText(`${expected.length} matches for “eggs”`);
  await expect(page.getByTestId('menu-flat').locator('[data-item]')).toHaveCount(expected.length);
  await expect(page).toHaveURL(/\?q=eggs$/);
  await page.getByTestId('menu-search').fill('granola');
  await expect(page.getByTestId('menu-flat').locator('[data-item]').first()).toBeVisible();
  await page.getByTestId('menu-search').fill('zzqx');
  await expect(page.getByTestId('menu-empty')).toBeVisible();
  await page.getByTestId('clear-search').click();
  await expect(page.getByTestId('menu-search')).toHaveValue('');
  await expect(page.getByTestId('menu-cover')).toBeVisible();
});

test('menu sort orders by price, using the glass price for wine', async ({ page }) => {
  await page.goto('/menu/?q=shiraz&sort=price-asc');
  await expect(page.getByTestId('menu-count')).toBeVisible();
  const prices = await page
    .getByTestId('menu-flat')
    .locator('[data-price]')
    .evaluateAll((els) => els.map((e) => Number((e.textContent ?? '').match(/\d+\.\d+/)?.[0])));
  expect(prices.length).toBeGreaterThan(1);
  expect(prices).toEqual([...prices].sort((a, b) => a - b));
});

test('menu book: deep link, refresh, page turns, keyboard, back', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/menu/#coffee');
  await expect(chapter(page, 'Coffee & Drinks')).toHaveAttribute('aria-current', 'true');
  await page.reload();
  await expect(chapter(page, 'Coffee & Drinks')).toHaveAttribute('aria-current', 'true');
  const position = page.getByTestId('menu-position');
  const before = await position.textContent();
  await page.getByTestId('menu-stage').focus();
  await page.keyboard.press('ArrowRight');
  await expect(position).not.toHaveText(before ?? '');
  await page.keyboard.press('ArrowLeft');
  await expect(position).toHaveText(before ?? '');
  await chapter(page, 'Bar').click();
  await expect(page).toHaveURL(/#bar$/);
  await page.goBack();
  await expect(chapter(page, 'Coffee & Drinks')).toHaveAttribute('aria-current', 'true');
  await page.getByTestId('menu-close').click();
  await expect(page.getByTestId('menu-cover')).toBeVisible();
});

test('legacy hash links redirect to the real routes', async ({ page }) => {
  await page.goto('/#reserve');
  await expect(page).toHaveURL(/\/book\/$/);
  await page.goto('/#menu/acai');
  await expect(page).toHaveURL(/\/menu\/#acai$/);
  await expect(chapter(page, 'Açai')).toHaveAttribute('aria-current', 'true');
});

test('mega menu opens on hover, links to a category, closes on Escape', async ({ page, isMobile }, info) => {
  test.skip(isMobile || info.project.name !== 'desktop-1440', 'hover interaction is desktop only');
  await page.goto('/about/');
  await page.getByRole('navigation', { name: 'Primary' }).getByRole('button', { name: 'Menu' }).hover();
  const mega = page.getByRole('dialog', { name: 'Menu overview' });
  await expect(mega).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(mega).toBeHidden();
  await page.mouse.move(10, 10);
  await page.getByRole('navigation', { name: 'Primary' }).getByRole('button', { name: 'Menu' }).hover();
  await mega.getByRole('link', { name: /Bar/ }).click();
  await expect(page).toHaveURL(/\/menu\/#bar$/);
  await expect(chapter(page, 'Bar')).toHaveAttribute('aria-current', 'true');
});
