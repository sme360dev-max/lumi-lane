'use client';

import { useEffect, useRef } from 'react';
import { ResponsivePicture } from '@/components/ui/ResponsivePicture';
import type { PricingColumn } from '@/types/menu';
import { formatPrice, type BookItem } from './bookLayout';
import { OrderControl } from './OrderControl';

/**
 * Lumi has only a few real dish photos. Each is shown only on the item it genuinely depicts
 * (the alt text is the photo's existing description from the home page).
 */
const PHOTOS: Record<string, { name: string; alt: string }> = {
  'coffee-cafe-latte': { name: 'coffee', alt: 'Latte with leaf art, seen from above' },
  'coffee-hot-chocolate': { name: 'choco', alt: 'Hot chocolate topped with marshmallows, seen from above' },
  'brunch-chilli-eggs': { name: 'food', alt: 'Scrambled eggs on sourdough with roasted tomatoes, seen from above' },
};

/** Item details and ordering: a drawer from the right on desktop, a bottom sheet on phones. */
export function MenuItemSheet({
  entry,
  pricing,
  onClose,
}: {
  entry: BookItem;
  pricing: PricingColumn['groups'];
  onClose: () => void;
}) {
  const { item } = entry;
  const panelRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);
  const photo = PHOTOS[item.id];

  useEffect(() => {
    closeRef.current = onClose;
  });

  useEffect(() => {
    const panel = panelRef.current;
    const lastFocus = document.activeElement as HTMLElement | null;
    panel?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        closeRef.current();
        return;
      }
      if (event.key !== 'Tab' || !panel) return;
      const focusable = [
        ...panel.querySelectorAll<HTMLElement>('button:not([disabled]), a[href], input, select, textarea'),
      ];
      const first = focusable[0];
      const last = focusable.at(-1);
      if (!first || !last) return;
      const current = document.activeElement;
      if (event.shiftKey && (current === first || current === panel)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && current === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKey);
    const { overflow } = document.documentElement.style;
    document.documentElement.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKey);
      document.documentElement.style.overflow = overflow;
      lastFocus?.focus?.({ preventScroll: true });
    };
  }, []);

  const description = 'description' in item ? item.description : undefined;

  return (
    <div className="isheet" role="dialog" aria-modal="true" aria-labelledby="item-sheet-title" data-testid="item-sheet">
      <button type="button" className="isheet-scrim" onClick={onClose} aria-label="Close" tabIndex={-1} />
      <div className="isheet-panel" ref={panelRef} tabIndex={-1}>
        <button type="button" className="isheet-close" onClick={onClose} aria-label="Close" data-testid="item-close">
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
            <path d="M6 6l12 12M18 6 6 18" />
          </svg>
        </button>
        {photo && (
          <div className="isheet-photo">
            <ResponsivePicture
              name={photo.name}
              widths={[480, 800]}
              sizes="220px"
              alt={photo.alt}
              width={1254}
              height={1254}
            />
          </div>
        )}
        <div className="isheet-body">
          <p className="isheet-cat">
            {entry.categoryLabel} · {entry.sectionLabel}
          </p>
          <div className="isheet-head">
            <h2 id="item-sheet-title" className="isheet-title">
              {item.name}
            </h2>
            {item.kind === 'std' && <span className="isheet-price">{formatPrice(item.price)}</span>}
          </div>
          {item.kind === 'wine' && (
            <>
              <p className="isheet-region">{item.region}</p>
              <dl className="isheet-prices">
                {(
                  [
                    ['By the glass', item.glass],
                    ['By the bottle', item.bottle],
                  ] as const
                )
                  .filter(([, price]) => price !== '-')
                  .map(([label, price]) => (
                    <div key={label}>
                      <dt>{label}</dt>
                      <dd>{formatPrice(price)}</dd>
                    </div>
                  ))}
              </dl>
            </>
          )}
          {description && <p className="isheet-desc">{description}</p>}
          {item.kind === 'acai' && pricing.length > 0 && (
            <dl className="isheet-prices">
              {pricing.flatMap((g) =>
                g.rows.map((r) => (
                  <div key={`${g.title}-${r.label}`}>
                    <dt>
                      {g.title} · {r.label}
                    </dt>
                    <dd>{formatPrice(r.price)}</dd>
                  </div>
                )),
              )}
            </dl>
          )}
        </div>
        <div className="isheet-foot">
          <OrderControl itemId={item.id} name={item.name} className="mt-0" />
        </div>
      </div>
    </div>
  );
}
