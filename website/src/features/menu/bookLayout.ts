// The menu book's pure logic: turn the menu (from Django, or the built-in snapshot) into book
// sections and printed pages, plus search, sort, highlighting and the URL view state.
// No React here, so it is covered by the unit tests.
import type { MenuCategory, MenuItem, PricingColumn } from '@/types/menu';

/** A menu item with the tab and section it belongs to. */
export interface BookItem {
  item: MenuItem;
  categoryId: string;
  categoryLabel: string;
  sectionKey: string;
  sectionLabel: string;
}

export type Block =
  | { kind: 'items'; items: BookItem[]; wine: boolean }
  | { kind: 'pricing'; groups: PricingColumn['groups'] }
  | { kind: 'notice'; title: string; text: string };

/** One printed page of the book. `part` / `parts` number the pages of the same section. */
export interface Leaf {
  key: string;
  categoryId: string;
  categoryLabel: string;
  sectionKey: string;
  label: string;
  note?: string;
  blocks: Block[];
  part: number;
  parts: number;
}

export const CONTENTS = 'contents';

export const SORTS = [
  ['recommended', 'Recommended'],
  ['price-asc', 'Price: low to high'],
  ['price-desc', 'Price: high to low'],
  ['az', 'A–Z'],
] as const;
export type Sort = (typeof SORTS)[number][0];

export const sectionKey = (categoryId: string, title: string) =>
  `${categoryId}/${title
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')}`;

/** Every list item, in menu order, with its tab and section. */
export function bookItems(menu: MenuCategory[]): BookItem[] {
  return menu.flatMap((c) =>
    c.columns.flatMap((col) =>
      col.kind === 'list'
        ? col.items.map((item) => ({
            item,
            categoryId: c.id,
            categoryLabel: c.label,
            sectionKey: sectionKey(c.id, col.title),
            sectionLabel: col.title,
          }))
        : [],
    ),
  );
}

/** Price used for sorting: the printed price; wine by the glass, or the bottle when there is no glass. */
export function sortPrice(item: MenuItem): number | null {
  if (item.kind === 'std') return item.priceCents;
  if (item.kind === 'wine') return item.glassCents ?? item.bottleCents;
  return null;
}

export function sortItems(items: BookItem[], sort: Sort): BookItem[] {
  const list = [...items];
  const byName = (a: BookItem, b: BookItem) => a.item.name.localeCompare(b.item.name, 'en-AU');
  // Items without a single price (açai bowls, priced by size) go last in either price order.
  const price = (b: BookItem, missing: number) => sortPrice(b.item) ?? missing;
  if (sort === 'price-asc') list.sort((a, b) => price(a, Infinity) - price(b, Infinity) || byName(a, b));
  else if (sort === 'price-desc') list.sort((a, b) => price(b, -Infinity) - price(a, -Infinity) || byName(a, b));
  else if (sort === 'az') list.sort(byName);
  return list;
}

const fold = (text: string) =>
  text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();

/** Searches item names and descriptions (and a wine's region). */
export function matches(entry: BookItem, query: string): boolean {
  const q = fold(query.trim());
  if (!q) return false;
  const { item } = entry;
  const text = [item.name, 'description' in item ? item.description : '', item.kind === 'wine' ? item.region : '']
    .filter(Boolean)
    .join(' ');
  return fold(text).includes(q);
}

export function search(items: BookItem[], query: string, sort: Sort): BookItem[] {
  return sortItems(
    items.filter((entry) => matches(entry, query)),
    sort,
  );
}

/** Splits text around the query so matching parts can be highlighted. */
export function highlightParts(text: string, query: string): Array<{ text: string; hit: boolean }> {
  const needle = fold(query.trim());
  if (!needle) return [{ text, hit: false }];
  const lower = fold(text);
  // Folding can change length (e.g. decomposed accents); only highlight when positions still line up.
  if (lower.length !== text.length) return [{ text, hit: false }];
  const parts: Array<{ text: string; hit: boolean }> = [];
  let from = 0;
  for (let at = lower.indexOf(needle); at !== -1; at = lower.indexOf(needle, from)) {
    if (at > from) parts.push({ text: text.slice(from, at), hit: false });
    parts.push({ text: text.slice(at, at + needle.length), hit: true });
    from = at + needle.length;
  }
  if (from < text.length) parts.push({ text: text.slice(from), hit: false });
  return parts;
}

// ── Pagination ───────────────────────────────────────────────────────────────
// Pages have a fixed height (it is a book), so items are laid out by an estimated height budget
// rather than a fixed count: Lumi's brunch descriptions are long, its coffee list is one line each.
// Leaves still scroll on their own if an estimate is ever short.

const BUDGET = 480;
const HEADING = 64;
const NOTE = 34;

function itemHeight(item: MenuItem): number {
  const description = 'description' in item ? (item.description ?? '') : '';
  const nameLines = Math.ceil(item.name.length / 20);
  const base = 26 + nameLines * 24;
  if (item.kind === 'wine') return base + 22;
  return base + (description ? Math.ceil(description.length / 36) * 21 : 0);
}

const pricingHeight = (groups: PricingColumn['groups']) => groups.reduce((h, g) => h + 44 + g.rows.length * 30, 0) + 40;

/**
 * Lays the menu out as book pages: a contents page, then each section of each tab in menu order.
 * A tab's notice (e.g. dietary requirements) goes at the foot of that tab's last page when it fits.
 */
export function buildLeaves(menu: MenuCategory[], sort: Sort): Leaf[] {
  const leaves: Leaf[] = [];
  for (const category of menu) {
    const start = leaves.length;
    const pricingNote = category.columns.find((c): c is PricingColumn => c.kind === 'pricing')?.note;
    for (const column of category.columns) {
      if (column.kind === 'notice') {
        const last = leaves.at(-1);
        const block: Block = { kind: 'notice', title: column.title, text: column.text };
        if (last && leaves.length > start && leafHeight(last) + 110 <= BUDGET) last.blocks.push(block);
        else
          leaves.push({
            key: sectionKey(category.id, column.title),
            categoryId: category.id,
            categoryLabel: category.label,
            sectionKey: sectionKey(category.id, column.title),
            label: column.title,
            blocks: [block],
            part: 1,
            parts: 1,
          });
        continue;
      }
      if (column.kind === 'pricing') {
        leaves.push({
          key: sectionKey(category.id, 'pricing'),
          categoryId: category.id,
          categoryLabel: category.label,
          sectionKey: sectionKey(category.id, 'pricing'),
          label: category.label,
          note: column.note,
          blocks: [{ kind: 'pricing', groups: column.groups }],
          part: 1,
          parts: 1,
        });
        continue;
      }
      const key = sectionKey(category.id, column.title);
      const entries = sortItems(
        column.items.map((item) => ({
          item,
          categoryId: category.id,
          categoryLabel: category.label,
          sectionKey: key,
          sectionLabel: column.title,
        })),
        sort,
      );
      // Açai bowls carry no price of their own: the section note points to the size table.
      const note = column.note ?? (column.items.some((i) => i.kind === 'acai') ? pricingNote : undefined);
      const pages: BookItem[][] = [];
      let used = HEADING + (note ? NOTE : 0) + (column.wine ? 26 : 0);
      for (const entry of entries) {
        const h = itemHeight(entry.item);
        const page = pages.at(-1);
        if (page && used + h <= BUDGET) {
          page.push(entry);
          used += h;
        } else {
          pages.push([entry]);
          used = HEADING + (pages.length === 1 && note ? NOTE : 0) + (column.wine ? 26 : 0) + h;
        }
      }
      pages.forEach((items, index) =>
        leaves.push({
          key: `${key}#${index + 1}`,
          categoryId: category.id,
          categoryLabel: category.label,
          sectionKey: key,
          label: column.title,
          note: index === 0 ? note : undefined,
          blocks: [{ kind: 'items', items, wine: Boolean(column.wine) }],
          part: index + 1,
          parts: pages.length,
        }),
      );
    }
  }
  return [
    {
      key: CONTENTS,
      categoryId: '',
      categoryLabel: '',
      sectionKey: CONTENTS,
      label: 'Contents',
      blocks: [],
      part: 1,
      parts: 1,
    },
    ...leaves,
  ];
}

function leafHeight(leaf: Leaf): number {
  let h = HEADING + (leaf.note ? NOTE : 0);
  for (const block of leaf.blocks) {
    if (block.kind === 'items') h += (block.wine ? 26 : 0) + block.items.reduce((s, e) => s + itemHeight(e.item), 0);
    else if (block.kind === 'pricing') h += pricingHeight(block.groups);
    else h += 110;
  }
  return h;
}

// ── URL view state ───────────────────────────────────────────────────────────
// The tab (or tab/section) lives in the hash, as before (/menu/#bar, linked from the mega menu);
// search, sort and the open item live in the query string.

export interface MenuView {
  q: string;
  sort: Sort;
  item: string;
}
export const defaultView: MenuView = { q: '', sort: 'recommended', item: '' };

export function parseView(search: string, isItem: (id: string) => boolean): MenuView {
  const params = new URLSearchParams(search);
  const sort = params.get('sort') ?? '';
  const item = params.get('item') ?? '';
  return {
    q: (params.get('q') ?? '').slice(0, 60),
    sort: SORTS.some(([key]) => key === sort) ? (sort as Sort) : 'recommended',
    item: isItem(item) ? item : '',
  };
}

export function viewToSearch(view: MenuView): string {
  const params = new URLSearchParams();
  if (view.q.trim()) params.set('q', view.q.trim());
  if (view.sort !== 'recommended') params.set('sort', view.sort);
  if (view.item) params.set('item', view.item);
  const text = params.toString();
  return text ? `?${text}` : '';
}

/** Index of the first page for a hash such as "bar" or "bar/red", or -1 when it names nothing. */
export function leafForHash(leaves: Leaf[], hash: string): number {
  const target = decodeURIComponent(hash.replace(/^#/, ''));
  if (!target) return -1;
  const bySection = leaves.findIndex((l) => l.sectionKey === target);
  return bySection >= 0 ? bySection : leaves.findIndex((l) => l.categoryId === target);
}
