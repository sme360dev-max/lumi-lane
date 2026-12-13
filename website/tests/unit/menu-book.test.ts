// The menu book's layout, search and sort (src/features/menu/bookLayout.ts) against the real snapshot.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import {
  bookItems,
  buildLeaves,
  CONTENTS,
  leafForHash,
  parseView,
  search,
  sectionKey,
  sortItems,
  sortPrice,
  viewToSearch,
} from '../../src/features/menu/bookLayout.ts';
import type { MenuCategory, MenuItem } from '../../src/types/menu.ts';

const MENU: MenuCategory[] = JSON.parse(
  readFileSync(new URL('../../src/data/menu-snapshot.json', import.meta.url), 'utf8'),
).categories;
const listItems = (c: MenuCategory) => c.columns.flatMap((col) => (col.kind === 'list' ? col.items : []));
const leafItems = (leaves: ReturnType<typeof buildLeaves>) =>
  leaves.flatMap((l) => l.blocks.flatMap((b) => (b.kind === 'items' ? b.items : [])));

test('every item of every tab is printed exactly once, in its own tab, in menu order', () => {
  const leaves = buildLeaves(MENU, 'recommended');
  assert.equal(leaves[0]?.key, CONTENTS);
  for (const c of MENU) {
    const printed = leafItems(leaves.filter((l) => l.categoryId === c.id)).map((e) => e.item.id);
    assert.deepEqual(
      printed,
      listItems(c).map((i) => i.id),
      c.label,
    );
  }
  const all = leafItems(leaves).map((e) => e.item.id);
  assert.equal(new Set(all).size, all.length);
  assert.equal(all.length, bookItems(MENU).length);
});

test('tabs keep Lumi’s order and every notice and price table is printed', () => {
  const leaves = buildLeaves(MENU, 'recommended');
  const order = [...new Set(leaves.map((l) => l.categoryId).filter(Boolean))];
  assert.deepEqual(
    order,
    MENU.map((c) => c.id),
  );
  const notices = MENU.flatMap((c) => c.columns.filter((col) => col.kind === 'notice'));
  const pricing = MENU.flatMap((c) => c.columns.filter((col) => col.kind === 'pricing'));
  assert.equal(leaves.flatMap((l) => l.blocks.filter((b) => b.kind === 'notice')).length, notices.length);
  assert.equal(leaves.flatMap((l) => l.blocks.filter((b) => b.kind === 'pricing')).length, pricing.length);
});

test('sorting keeps every item and orders wine by glass, then bottle price', () => {
  const items = bookItems(MENU);
  for (const sort of ['price-asc', 'price-desc', 'az'] as const) {
    const leaves = buildLeaves(MENU, sort);
    assert.equal(leafItems(leaves).length, items.length, sort);
  }
  const wines = items.filter((e) => e.item.kind === 'wine');
  const asc = sortItems(wines, 'price-asc').map((e) => sortPrice(e.item)!);
  assert.deepEqual(
    asc,
    [...asc].sort((a, b) => a - b),
  );
  const glassAndBottle = wines.find((e) => e.item.kind === 'wine' && e.item.glassCents && e.item.bottleCents);
  if (glassAndBottle?.item.kind === 'wine')
    assert.equal(sortPrice(glassAndBottle.item), glassAndBottle.item.glassCents);
  const bottleOnly = wines.find((e) => e.item.kind === 'wine' && !e.item.glassCents);
  if (bottleOnly?.item.kind === 'wine') assert.equal(sortPrice(bottleOnly.item), bottleOnly.item.bottleCents);
});

test('search matches names and descriptions, ignoring case and accents', () => {
  const items = bookItems(MENU);
  const text = (i: MenuItem) => `${i.name} ${'description' in i ? (i.description ?? '') : ''}`.toLowerCase();
  const eggs = search(items, 'EGGS', 'recommended');
  assert.equal(eggs.length, items.filter((e) => text(e.item).includes('eggs')).length);
  assert.ok(eggs.length > 0);
  assert.ok(search(items, 'acai', 'recommended').length >= search(items, 'açai', 'recommended').length);
  assert.equal(search(items, 'zzqx', 'recommended').length, 0);
  assert.equal(search(items, '   ', 'recommended').length, 0);
});

test('hash and query string links', () => {
  const leaves = buildLeaves(MENU, 'recommended');
  for (const c of MENU) assert.equal(leaves[leafForHash(leaves, `#${c.id}`)]?.categoryId, c.id);
  // Sections share pages, so a section link opens the page where that section starts.
  const starts = (hash: string, title: string) =>
    leaves[leafForHash(leaves, hash)]?.blocks.some((b) => b.kind === 'items' && b.title === title && !b.continued);
  assert.ok(starts('#bar/red', 'Red'));
  for (const c of MENU)
    for (const col of c.columns)
      if (col.kind === 'list') assert.ok(starts(`#${sectionKey(c.id, col.title)}`, col.title), `${c.id}: ${col.title}`);
  assert.equal(leafForHash(leaves, '#nothing'), -1);
  assert.equal(leafForHash(leaves, ''), -1);
  const id = bookItems(MENU)[0]!.item.id;
  const view = parseView(`?q=latte&sort=az&item=${id}`, (x) => x === id);
  assert.deepEqual(view, { q: 'latte', sort: 'az', item: id });
  assert.equal(viewToSearch(view), `?q=latte&sort=az&item=${id}`);
  assert.deepEqual(
    parseView('?sort=bogus&item=nope', () => false),
    { q: '', sort: 'recommended', item: '' },
  );
});
