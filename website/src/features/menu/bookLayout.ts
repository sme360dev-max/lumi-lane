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
  | {
      kind: 'items';
      sectionKey: string;
      title: string;
      note?: string;
      /** The section started on an earlier page. */
      continued: boolean;
      items: BookItem[];
      wine: boolean;
    }
  | { kind: 'pricing'; sectionKey: string; title: string; note: string; groups: PricingColumn['groups'] }
  | { kind: 'notice'; sectionKey: string; title: string; text: string };

/** One printed page of the book. `part` / `parts` number the pages of the same section. */
export interface Leaf {
  key: string;
  categoryId: string;
  categoryLabel: string;
  /** First section on the page. */
  sectionKey: string;
  /** Every section that appears on the page. */
  sections: string[];
  label: string;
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

// ── Prices ───────────────────────────────────────────────────────────────────
// One rule everywhere: two decimals. The API may send "25.9", "$25.9", "3.5" or "12.00".

export function formatPrice(printed: string, dollar = true): string {
  const n = Number(printed.replace(/[$,\s]/g, ''));
  if (!printed.trim() || printed.trim() === '-' || !Number.isFinite(n)) return printed;
  return `${dollar ? '$' : ''}${n.toFixed(2)}`;
}

// ── Pagination ───────────────────────────────────────────────────────────────
// Pages have a fixed height (it is a book). Each tab starts on a new page; within a tab, sections
// flow on and fill every page, continuing onto the next page with a "continued" label.
// Heights are estimates; a leaf still scrolls on its own if one is ever short.

const BUDGET = 530;
const KICKER = 30;
const SECTION = 58;
const NOTE = 34;
const WINE_HEAD = 26;

function itemHeight(item: MenuItem): number {
  const description = 'description' in item ? (item.description ?? '') : '';
  const nameLines = Math.ceil(item.name.length / 20);
  const base = 26 + nameLines * 24;
  if (item.kind === 'wine') return base + 22;
  return base + (description ? Math.ceil(description.length / 36) * 21 : 0);
}

const pricingHeight = (groups: PricingColumn['groups']) => groups.reduce((h, g) => h + 44 + g.rows.length * 30, 0) + 40;

export function buildLeaves(menu: MenuCategory[], sort: Sort): Leaf[] {
  const leaves: Leaf[] = [];
  for (const category of menu) {
    const pages: Block[][] = [];
    let used = 0;
    const newPage = () => {
      pages.push([]);
      used = KICKER;
    };
    newPage();
    const place = (block: Block, height: number) => {
      if (used + height > BUDGET && pages.at(-1)!.length) newPage();
      pages.at(-1)!.push(block);
      used += height;
    };
    const pricingNote = category.columns.find((c): c is PricingColumn => c.kind === 'pricing')?.note;
    for (const column of category.columns) {
      if (column.kind === 'notice') {
        place(
          { kind: 'notice', sectionKey: sectionKey(category.id, column.title), title: column.title, text: column.text },
          110,
        );
        continue;
      }
      if (column.kind === 'pricing') {
        place(
          {
            kind: 'pricing',
            sectionKey: sectionKey(category.id, 'pricing'),
            title: category.label,
            note: column.note,
            groups: column.groups,
          },
          SECTION + NOTE + pricingHeight(column.groups),
        );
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
      let block: Extract<Block, { kind: 'items' }> | null = null;
      for (const entry of entries) {
        const h = itemHeight(entry.item);
        if (block && used + h <= BUDGET) {
          block.items.push(entry);
          used += h;
          continue;
        }
        const continued: boolean = block !== null;
        const head = SECTION + (!continued && note ? NOTE : 0) + (column.wine ? WINE_HEAD : 0);
        // Never leave a section title alone at the foot of a page.
        if (used + head + h > BUDGET && pages.at(-1)!.length) newPage();
        block = {
          kind: 'items',
          sectionKey: key,
          title: column.title,
          note: continued ? undefined : note,
          continued,
          items: [entry],
          wine: Boolean(column.wine),
        };
        pages.at(-1)!.push(block);
        used += head + h;
      }
    }
    pages
      .filter((blocks) => blocks.length)
      .forEach((blocks, index, all) =>
        leaves.push({
          key: `${category.id}#${index + 1}`,
          categoryId: category.id,
          categoryLabel: category.label,
          sectionKey: blocks[0]!.sectionKey,
          sections: [...new Set(blocks.map((b) => b.sectionKey))],
          label: category.label,
          blocks,
          part: index + 1,
          parts: all.length,
        }),
      );
  }
  return [
    {
      key: CONTENTS,
      categoryId: '',
      categoryLabel: '',
      sectionKey: CONTENTS,
      sections: [],
      label: 'Contents',
      blocks: [],
      part: 1,
      parts: 1,
    },
    ...leaves,
  ];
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
  // A section that continues across pages opens on the page where it starts.
  const bySection = leaves.findIndex((l) => l.sections.includes(target));
  return bySection >= 0 ? bySection : leaves.findIndex((l) => l.categoryId === target);
}
