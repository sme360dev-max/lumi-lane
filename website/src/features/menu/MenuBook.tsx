'use client';

import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type KeyboardEvent,
  type PointerEvent,
} from 'react';
import { useCart } from '@/features/cart/CartProvider';
import type { MenuCategory, MenuItem, PricingColumn } from '@/types/menu';
import { MenuItemSheet } from './MenuItemSheet';
import {
  CONTENTS,
  SORTS,
  bookItems,
  buildLeaves,
  defaultView,
  formatPrice,
  highlightParts,
  leafForHash,
  parseView,
  search,
  viewToSearch,
  type Block,
  type BookItem,
  type Leaf,
  type MenuView,
  type Sort,
} from './bookLayout';

const desktop = '(min-width: 760px)';
const clock = () => performance.now();

type Turn = {
  id: number;
  direction: 'next' | 'previous' | 'open' | 'close';
  front?: Leaf;
  back?: Leaf;
  closingPages?: Leaf[];
};

function subscribeWidth(callback: () => void) {
  const list = window.matchMedia(desktop);
  list.addEventListener('change', callback);
  return () => list.removeEventListener('change', callback);
}

/** Search, sort and the open item, mirrored in the query string (?q=&sort=&item=). */
function createViewStore(read: () => MenuView) {
  let view = typeof window === 'undefined' ? defaultView : read();
  let timer = 0;
  const listeners = new Set<() => void>();
  const emit = () => listeners.forEach((listener) => listener());
  const sync = () => {
    window.clearTimeout(timer);
    view = read();
    emit();
  };
  return {
    get: () => view,
    sync,
    subscribe(listener: () => void) {
      listeners.add(listener);
      window.addEventListener('popstate', sync);
      return () => {
        listeners.delete(listener);
        window.removeEventListener('popstate', sync);
        window.clearTimeout(timer);
      };
    },
    set(patch: Partial<MenuView>, push = false) {
      view = { ...view, ...patch };
      emit();
      window.clearTimeout(timer);
      const write = () => {
        const url = window.location.pathname + viewToSearch(view) + window.location.hash;
        if (url === window.location.pathname + window.location.search + window.location.hash) return;
        if (push) window.history.pushState(null, '', url);
        else window.history.replaceState(null, '', url);
      };
      if ('q' in patch && !push) timer = window.setTimeout(write, 160);
      else write();
    },
  };
}

/** After a jump, show the whole open book with its top edge just under the fixed header. */
function revealBook(stage: HTMLElement | null) {
  if (!stage) return;
  const header = document.querySelector('header')?.getBoundingClientRect().bottom ?? 0;
  const top = stage.getBoundingClientRect().top + window.scrollY - Math.max(0, header) - 12;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  window.scrollTo({ top: Math.max(0, top), behavior: reduce ? 'auto' : 'smooth' });
}

function setHash(hash: string, push: boolean) {
  const url = window.location.pathname + window.location.search + (hash ? `#${hash}` : '');
  if (url === window.location.pathname + window.location.search + window.location.hash) return;
  if (push) window.history.pushState(null, '', url);
  else window.history.replaceState(null, '', url);
}

function Mark({ text, query }: { text: string; query: string }) {
  return highlightParts(text, query).map((part, index) =>
    part.hit ? <mark key={index}>{part.text}</mark> : part.text,
  );
}

/** "-" in a wine price means "not offered that way". */
function WinePrice({ value, label }: { value: string; label: string }) {
  return value === '-' ? (
    <span className="menu-wine-none">
      <span aria-hidden="true">—</span>
      <span className="sr-only">
        {label}: not available. {/* keeps the row readable in a screen reader */}
      </span>
    </span>
  ) : (
    <span>
      <span className="sr-only">{label}: </span>
      {formatPrice(value, false)}
    </span>
  );
}

function AddRound({ item, onOpen }: { item: MenuItem; onOpen: (id: string) => void }) {
  const { offers, quantities, change } = useCart();
  const [added, setAdded] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  const options = offers.get(item.id);
  if (!options?.length) return null;
  const single = options.length === 1 ? options[0] : undefined;
  const inOrder = options.reduce((n, o) => n + (quantities[o.key] ?? 0), 0);

  const add = () => {
    if (!single) {
      onOpen(item.id);
      return;
    }
    change(single.key, 1);
    setAdded(true);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setAdded(false), 1400);
  };

  return (
    <button
      type="button"
      onClick={add}
      className="menu-add"
      aria-label={
        single
          ? `Add ${item.name} to your order${inOrder ? ` (${inOrder} in your order)` : ''}`
          : `Choose an option for ${item.name}`
      }
      aria-haspopup={single ? undefined : 'dialog'}
      data-add={item.id}
    >
      <span className="sr-only" role="status">
        {added ? `${item.name} added to your order` : ''}
      </span>
      {added ? (
        <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
          <path d="m5 12.5 4.2 4.2L19 7" />
        </svg>
      ) : inOrder > 0 ? (
        <span className="menu-add-count" aria-hidden="true">
          {inOrder}
        </span>
      ) : (
        <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
          <path d="M12 5v14M5 12h14" />
        </svg>
      )}
    </button>
  );
}

function MenuLine({
  entry,
  query = '',
  onOpen,
  onLocate,
}: {
  entry: BookItem;
  query?: string;
  onOpen?: (id: string) => void;
  onLocate?: (sectionKey: string, itemId: string) => void;
}) {
  const { item } = entry;
  const description = 'description' in item ? item.description : undefined;
  return (
    <article
      className={item.kind === 'wine' ? 'menu-line menu-line-wine' : 'menu-line'}
      data-item={item.id}
      data-category={entry.categoryId}
    >
      <div className="menu-line-copy">
        {onLocate && (
          <button type="button" className="menu-result-section" onClick={() => onLocate(entry.sectionKey, item.id)}>
            {entry.categoryLabel} · {entry.sectionLabel}
          </button>
        )}
        <h3>
          {onOpen ? (
            <button
              type="button"
              className="menu-item-name"
              onClick={() => onOpen(item.id)}
              aria-haspopup="dialog"
              data-testid={`open-${item.id}`}
            >
              <Mark text={item.name} query={query} />
            </button>
          ) : (
            item.name
          )}
        </h3>
        {item.kind === 'wine' && (
          <p className="menu-region">
            <Mark text={item.region} query={query} />
          </p>
        )}
        {description && (
          <p>
            <Mark text={description} query={query} />
          </p>
        )}
      </div>
      {item.kind === 'wine' ? (
        <span className="menu-price menu-wine-prices" data-price>
          <WinePrice value={item.glass} label="Glass" />
          <WinePrice value={item.bottle} label="Bottle" />
        </span>
      ) : item.kind === 'std' ? (
        <span className="menu-price" data-price>
          {formatPrice(item.price)}
        </span>
      ) : (
        <span className="menu-price" />
      )}
      {onOpen ? <AddRound item={item} onOpen={onOpen} /> : <span className="menu-add-slot" />}
    </article>
  );
}

function BlockView({ block, onOpen }: { block: Block; onOpen?: (id: string) => void }) {
  if (block.kind === 'notice')
    return (
      <div className="menu-notice">
        <h3>{block.title}</h3>
        <p>{block.text}</p>
      </div>
    );
  if (block.kind === 'pricing')
    return (
      <div className="menu-pricing">
        <div className="menu-section-head">
          <h2>{block.title}</h2>
          <p>{block.note}</p>
        </div>
        {block.groups.map((g) => (
          <div key={g.title}>
            <h3>{g.title}</h3>
            <ul>
              {g.rows.map((r) => (
                <li key={r.label}>
                  <span>{r.label}</span>
                  <span aria-hidden="true" className="menu-leader" />
                  <span className="menu-price" data-price>
                    {formatPrice(r.price)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    );
  return (
    <div className="menu-lines">
      <div className="menu-section-head">
        <h2>
          {block.title}
          {block.continued && <span className="menu-continued"> continued</span>}
        </h2>
        {block.note && <p>{block.note}</p>}
      </div>
      {block.wine && (
        <div className="menu-wine-head" aria-hidden="true">
          <span />
          <span>Glass</span>
          <span>Bottle</span>
          <span />
        </div>
      )}
      {block.items.map((entry) => (
        <MenuLine key={entry.item.id} entry={entry} onOpen={onOpen} />
      ))}
    </div>
  );
}

function PrintFrame() {
  return (
    <svg className="menu-ornament" viewBox="0 0 180 250" preserveAspectRatio="none" fill="none" aria-hidden="true">
      <path d="M9 1h162q0 8 8 8v232q-8 0-8 8H9q0-8-8-8V9q8 0 8-8Z" stroke="currentColor" strokeWidth=".75" />
      <path d="M12 4h156q2 6 8 8v226q-6 2-8 8H12q-2-6-8-8V12q6-2 8-8Z" stroke="currentColor" strokeWidth=".55" />
    </svg>
  );
}

function ContentsPage({ menu, onLocate }: { menu: MenuCategory[]; onLocate?: (key: string) => void }) {
  return (
    <ol className="menu-contents">
      {menu.map((c, i) => (
        <li key={c.id}>
          <span className="menu-contents-n" aria-hidden="true">
            {String(i + 1).padStart(2, '0')}
          </span>
          <div>
            <h3>
              {onLocate ? (
                <button type="button" onClick={() => onLocate(c.id)}>
                  {c.label}
                </button>
              ) : (
                c.label
              )}
            </h3>
            <p>
              {c.columns
                .filter((col) => col.kind === 'list')
                .map((col) => col.title)
                .join(' · ')}
            </p>
          </div>
        </li>
      ))}
    </ol>
  );
}

function LeafContent({
  leaf,
  menu,
  onOpen,
  onLocate,
}: {
  leaf: Leaf;
  menu: MenuCategory[];
  onOpen?: (id: string) => void;
  onLocate?: (key: string) => void;
}) {
  const contents = leaf.key === CONTENTS;
  return (
    <>
      <PrintFrame />
      <div className={contents ? 'menu-leaf-heading menu-contents-heading' : 'menu-leaf-heading'}>
        {contents ? <h2>{leaf.label}</h2> : <p className="menu-leaf-chapter">{leaf.categoryLabel}</p>}
      </div>
      {contents ? (
        <ContentsPage menu={menu} onLocate={onLocate} />
      ) : (
        leaf.blocks.map((block, i) => <BlockView key={i} block={block} onOpen={onOpen} />)
      )}
      {leaf.parts > 1 && (
        <p className="menu-folio">
          {leaf.part} / {leaf.parts}
        </p>
      )}
    </>
  );
}

function CoverFace() {
  return (
    <span className="menu-cover-face">
      <PrintFrame />
      <span className="menu-cover-mark">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/logo-mark-light.svg" alt="" width={252} height={437} />
      </span>
      <span className="menu-cover-title">Lumi Lane</span>
      <span className="menu-cover-place">Our Menu</span>
      <span className="menu-cover-action">
        Open the menu <span aria-hidden="true">↗</span>
      </span>
    </span>
  );
}

export function MenuBook({ categories }: { categories: MenuCategory[] }) {
  const allItems = useMemo(() => bookItems(categories), [categories]);
  const [store] = useState(() =>
    createViewStore(() => parseView(window.location.search, (id) => allItems.some((e) => e.item.id === id))),
  );
  const view = useSyncExternalStore(store.subscribe, store.get, () => defaultView);
  const wide = useSyncExternalStore(
    subscribeWidth,
    () => window.matchMedia(desktop).matches,
    () => false,
  );
  const leaves = useMemo(() => buildLeaves(categories, view.sort), [categories, view.sort]);
  const [opened, setOpened] = useState(false);
  const [index, setIndex] = useState(0);
  const [turn, setTurn] = useState<Turn | null>(null);
  const sequence = useRef(0);
  const turnUntil = useRef(0);
  const gesture = useRef<{ id: number; x: number; y: number } | null>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const coverRef = useRef<HTMLButtonElement>(null);
  const explorerRef = useRef<HTMLDivElement>(null);

  const query = view.q.trim();
  const selected = allItems.find((e) => e.item.id === view.item);
  const safeIndex = Math.min(index, leaves.length - 1);
  const start = wide ? safeIndex - (safeIndex % 2) : safeIndex;
  const step = wide ? 2 : 1;
  const visible = leaves.slice(start, start + step);
  // The page that was asked for (a chapter can start on the right-hand page of a spread).
  const current = leaves[safeIndex]?.categoryId
    ? leaves[safeIndex]
    : (visible.find((l) => l.categoryId) ?? leaves[start + 1]);
  const activeCategory = opened ? current?.categoryId : undefined;
  const results = useMemo(() => (query ? search(allItems, query, view.sort) : []), [allItems, query, view.sort]);

  // Deep links: /menu/#bar (mega menu, old tab links) or /menu/#bar/red opens the book there.
  useLayoutEffect(() => {
    store.sync();
    const sync = () => {
      const at = leafForHash(leaves, window.location.hash);
      if (at < 0) return;
      setOpened(true);
      setIndex(at);
      setTurn(null);
      requestAnimationFrame(() => revealBook(stageRef.current));
    };
    sync();
    explorerRef.current?.closest('[data-menu-pending]')?.removeAttribute('data-menu-pending');
    window.addEventListener('hashchange', sync);
    return () => window.removeEventListener('hashchange', sync);
  }, [leaves, store]);

  // Keep the current chapter in view in the scrollable chapter strip (phones), without scrolling the page.
  const chaptersRef = useRef<HTMLElement>(null);
  useEffect(() => {
    const strip = chaptersRef.current;
    const button = strip?.querySelector<HTMLElement>('[aria-current]');
    if (!strip || !button || strip.scrollWidth <= strip.clientWidth) return;
    strip.scrollTo({ left: button.offsetLeft - strip.clientWidth / 2 + button.offsetWidth / 2, behavior: 'smooth' });
  }, [activeCategory]);

  function animate({ direction, ...pages }: Omit<Turn, 'id'>) {
    const now = clock();
    const paging = direction === 'next' || direction === 'previous';
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches || (paging && now < turnUntil.current)) {
      setTurn(null);
      return;
    }
    turnUntil.current = now + (wide ? 570 : 360);
    setTurn({ id: ++sequence.current, direction, ...pages });
  }

  function openBook() {
    setOpened(true);
    setIndex(0);
    animate({ direction: 'open', back: leaves[0] });
    requestAnimationFrame(() => stageRef.current?.focus({ preventScroll: true }));
  }

  function closeBook() {
    setOpened(false);
    setIndex(0);
    store.set({ q: '', item: '' });
    setHash('', false);
    animate({ direction: 'close', back: visible[0], closingPages: visible });
    requestAnimationFrame(() => coverRef.current?.focus({ preventScroll: true }));
  }

  function flip(direction: -1 | 1) {
    const next = start + direction * step;
    if (next < 0 || next >= leaves.length) return;
    animate({
      direction: direction > 0 ? 'next' : 'previous',
      front: direction > 0 ? visible.at(-1) : visible[0],
      back: leaves[next + (direction < 0 && wide ? 1 : 0)],
    });
    setIndex(next);
    const page = leaves.slice(next, next + step).find((l) => l.categoryId);
    setHash(page ? page.categoryId : '', false);
    const focused = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.testid : undefined;
    if ((next === 0 && focused === 'menu-prev') || (next + step >= leaves.length && focused === 'menu-next')) {
      stageRef.current?.focus({ preventScroll: true });
    }
  }

  /** Opens the book at a tab ("bar") or section ("bar/red"), optionally focusing an item. */
  function locate(key: string, itemId?: string) {
    const target = itemId
      ? leaves.findIndex((l) => l.blocks.some((b) => b.kind === 'items' && b.items.some((e) => e.item.id === itemId)))
      : leafForHash(leaves, key);
    setOpened(true);
    setIndex(Math.max(0, target));
    setTurn(null);
    store.set({ q: '', item: '' });
    setHash(itemId ? (leaves[Math.max(0, target)]?.categoryId ?? key) : key, true);
    requestAnimationFrame(() => {
      revealBook(stageRef.current);
      const el = itemId
        ? stageRef.current?.querySelector<HTMLElement>(`[data-testid="open-${CSS.escape(itemId)}"]`)
        : stageRef.current;
      el?.focus({ preventScroll: true });
    });
  }

  function readKeys(event: KeyboardEvent<HTMLDivElement>) {
    if (event.altKey || event.ctrlKey || event.metaKey || !opened || query) return;
    if ((event.target as HTMLElement).closest('input, select, textarea')) return;
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      event.preventDefault();
      flip(event.key === 'ArrowRight' ? 1 : -1);
    }
  }

  function resetSwipe(stage: HTMLDivElement) {
    gesture.current = null;
    delete stage.dataset.swipe;
    stage.style.removeProperty('--menu-swipe');
  }

  function moveSwipe(event: PointerEvent<HTMLDivElement>) {
    const from = gesture.current;
    if (!opened || from?.id !== event.pointerId) return;
    const dx = event.clientX - from.x;
    const dy = event.clientY - from.y;
    if (Math.abs(dx) < 10 || Math.abs(dx) < Math.abs(dy) * 1.2) return;
    const stage = event.currentTarget;
    stage.dataset.swipe = '';
    const atBoundary = dx > 0 ? start === 0 : start + step >= leaves.length;
    const travel = Math.max(-13, Math.min(13, dx * (atBoundary ? 0.05 : 0.17)));
    stage.style.setProperty('--menu-swipe', `${travel}px`);
  }

  function finishSwipe(event: PointerEvent<HTMLDivElement>) {
    const from = gesture.current;
    resetSwipe(event.currentTarget);
    if (from?.id !== event.pointerId || !opened || query) return;
    const dx = event.clientX - from.x;
    const dy = event.clientY - from.y;
    if (Math.abs(dx) > 42 && Math.abs(dx) > Math.abs(dy) * 1.35) flip(dx < 0 ? 1 : -1);
  }

  const openItem = (id: string) => store.set({ item: id }, true);
  const pageLabel =
    wide && visible.length > 1
      ? `Pages ${start + 1}–${start + 2} of ${leaves.length}`
      : `Page ${start + 1} of ${leaves.length}`;
  const pricingFor = (categoryId: string): PricingColumn['groups'] =>
    categories.find((c) => c.id === categoryId)?.columns.flatMap((col) => (col.kind === 'pricing' ? col.groups : [])) ??
    [];
  const sections = categories.map((c) => ({
    category: c,
    sections: c.columns.flatMap((col) => (col.kind === 'list' ? [col.title] : [])),
  }));
  const currentSection = opened && !query && current?.categoryId ? current.sectionKey : '';

  return (
    <div ref={explorerRef} className="menu-explorer" data-testid="menu-explorer" data-open={opened || undefined}>
      <nav ref={chaptersRef} className="menu-chapters" aria-label="Menu categories" data-testid="menu-chapters">
        {categories.map((c) => (
          <button
            key={c.id}
            type="button"
            onClick={() => locate(c.id)}
            aria-current={!query && activeCategory === c.id ? 'true' : undefined}
            data-testid={`chapter-${c.id}`}
          >
            {c.label}
          </button>
        ))}
      </nav>

      <div className="menu-toolbar" data-testid="menu-toolbar">
        <div className="menu-search">
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
            <circle cx="10.5" cy="10.5" r="5.5" />
            <path d="m15 15 4 4" />
          </svg>
          <input
            type="search"
            placeholder="Find a dish or drink"
            aria-label="Search the menu"
            value={view.q}
            onChange={(event) => store.set({ q: event.target.value })}
            maxLength={60}
            enterKeyHint="search"
            autoComplete="off"
            data-testid="menu-search"
          />
          {view.q && (
            <button type="button" aria-label="Clear search" onClick={() => store.set({ q: '' })}>
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
                <path d="M6 6l12 12M18 6 6 18" />
              </svg>
            </button>
          )}
        </div>
        <label className="menu-select">
          <span className="sr-only">Contents</span>
          <select
            aria-label="Contents"
            value={currentSection && leaves.some((l) => l.sections.includes(currentSection)) ? currentSection : ''}
            onChange={(event) => event.target.value && locate(event.target.value)}
            data-testid="menu-categories"
          >
            <option value="" disabled>
              Contents
            </option>
            {sections.map(({ category, sections: titles }) => (
              <optgroup key={category.id} label={category.label}>
                {titles.map((title) => {
                  const key = leaves
                    .flatMap((l) => (l.categoryId === category.id ? l.blocks : []))
                    .find((b) => b.kind === 'items' && b.title === title)?.sectionKey;
                  return key ? (
                    <option key={key} value={key}>
                      {title}
                    </option>
                  ) : null;
                })}
              </optgroup>
            ))}
          </select>
        </label>
        <label className="menu-select menu-sort">
          <span className="sr-only">Sort the menu</span>
          <select
            aria-label="Sort the menu"
            value={view.sort}
            onChange={(event) => store.set({ sort: event.target.value as Sort })}
            data-testid="menu-sort"
          >
            {SORTS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {query ? (
        <section className="menu-results" aria-label="Search results">
          <div className="menu-results-head">
            <h2>Search results</h2>
            <p aria-live="polite" data-testid="menu-count">
              {results.length} {results.length === 1 ? 'match' : 'matches'} for “{query}”
            </p>
            <button type="button" className="menu-link" onClick={() => store.set({ q: '' })}>
              Back to the menu
            </button>
          </div>
          {results.length > 0 ? (
            <div className="menu-result-lines" data-testid="menu-flat">
              {results.map((entry) => (
                <MenuLine key={entry.item.id} entry={entry} query={query} onOpen={openItem} onLocate={locate} />
              ))}
            </div>
          ) : (
            <div className="menu-empty" data-testid="menu-empty">
              <p>Nothing on the menu matches that. Try a dish, drink or ingredient, such as eggs, açai or latte.</p>
              <button
                type="button"
                className="menu-link"
                onClick={() => store.set({ q: '' })}
                data-testid="clear-search"
              >
                Clear search
              </button>
            </div>
          )}
        </section>
      ) : (
        <div className="menu-reader" onKeyDown={readKeys}>
          <div
            ref={stageRef}
            className="menu-stage"
            data-testid="menu-stage"
            role={opened ? 'region' : undefined}
            aria-label={opened ? 'Menu book' : undefined}
            tabIndex={opened ? 0 : undefined}
            data-transition={turn?.direction}
            data-spread={(opened && wide) || undefined}
            onPointerDown={(event) => {
              if (event.pointerType === 'touch' && !(event.target as HTMLElement).closest('button, a, input, select')) {
                gesture.current = { id: event.pointerId, x: event.clientX, y: event.clientY };
              }
            }}
            onPointerMove={moveSwipe}
            onPointerUp={finishSwipe}
            onPointerCancel={(event) => resetSwipe(event.currentTarget)}
          >
            {(opened || turn?.closingPages) && (
              <div className="menu-spread" data-testid="menu-spread" inert={!opened}>
                {(turn?.closingPages ?? visible).map((leaf) => (
                  <section key={leaf.key} className="menu-leaf" aria-label={leaf.label} data-leaf={leaf.key}>
                    <LeafContent leaf={leaf} menu={categories} onOpen={openItem} onLocate={(key) => locate(key)} />
                  </section>
                ))}
                {wide && (turn?.closingPages ?? visible).length === 1 && (
                  <div className="menu-leaf menu-blank" aria-hidden="true" />
                )}
              </div>
            )}
            {!opened && (
              <button
                type="button"
                className="menu-cover"
                ref={coverRef}
                onClick={openBook}
                data-testid="menu-cover"
                aria-label="Open the menu"
              >
                <CoverFace />
              </button>
            )}

            {turn && (
              <div
                key={turn.id}
                className="menu-turn"
                data-direction={turn.direction}
                onAnimationEnd={(event) => {
                  if (event.currentTarget === event.target) setTurn((now) => (now?.id === turn.id ? null : now));
                }}
                aria-hidden="true"
                inert
              >
                <div className="menu-turn-face menu-turn-front">
                  {turn.front ? <LeafContent leaf={turn.front} menu={categories} /> : <CoverFace />}
                </div>
                <div className="menu-turn-face menu-turn-back">
                  {turn.back && <LeafContent leaf={turn.back} menu={categories} />}
                </div>
              </div>
            )}
          </div>
          <nav className="menu-pagination" aria-label="Menu pages" inert={!opened} data-closed={!opened || undefined}>
            <button
              type="button"
              aria-label="Previous page"
              onClick={() => flip(-1)}
              disabled={start === 0}
              data-testid="menu-prev"
            >
              <span aria-hidden="true">←</span> <span>Previous</span>
            </button>
            <span className="menu-page-position" aria-live="polite" aria-atomic="true" data-testid="menu-position">
              {pageLabel}
              <span className="sr-only">. {visible.map((leaf) => leaf.label).join(', ')}</span>
            </span>
            <button
              type="button"
              aria-label="Next page"
              onClick={() => flip(1)}
              disabled={start + step >= leaves.length}
              data-testid="menu-next"
            >
              <span>Next</span> <span aria-hidden="true">→</span>
            </button>
            <button type="button" className="menu-close menu-link" onClick={closeBook} data-testid="menu-close">
              Close menu
            </button>
          </nav>
        </div>
      )}
      {selected && (
        <MenuItemSheet
          key={selected.item.id}
          entry={selected}
          pricing={pricingFor(selected.categoryId)}
          onClose={() => store.set({ item: '' })}
        />
      )}
    </div>
  );
}
