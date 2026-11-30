'use client';

import { usePathname } from 'next/navigation';
import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { ButtonLink, buttonClass } from '@/components/ui/Button';
import type { OrderSummary } from '@/features/account/api';
import { formatAUD } from './cartData';
import { CheckoutForm } from './CheckoutForm';
import { useCart } from './CartProvider';
import { QuantityControl } from './QuantityControl';
import styles from './CartDrawer.module.css';

const focus =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ember';

export function CartDrawer() {
  const { lines, count, subtotal, change, remove, clear } = useCart();
  const [placed, setPlaced] = useState<OrderSummary | null>(null);
  const [placing, setPlacing] = useState(false);
  const [requestId, setRequestId] = useState('');
  const pathname = usePathname();
  const [reviewing, setReviewing] = useState(false);
  const atCheckout = reviewing && lines.length > 0;
  const heading = useRef<HTMLHeadingElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const unlock = useRef<(() => void) | null>(null);
  const itemCount = `${count} ${count === 1 ? 'item' : 'items'}`;

  const open = () => {
    const panel = dialog.current;
    if (!panel || panel.open) return;

    const root = document.documentElement;
    const { overflow, scrollbarGutter } = root.style;
    root.style.scrollbarGutter = 'stable';
    root.style.overflow = 'hidden';
    unlock.current = () => {
      root.style.overflow = overflow;
      root.style.scrollbarGutter = scrollbarGutter;
    };
    panel.showModal();
    closeButton.current?.focus({ preventScroll: true });
  };

  const close = () => dialog.current?.close();
  const restore = () => {
    setReviewing(false);
    setPlaced(null);
    unlock.current?.();
    unlock.current = null;
    trigger.current?.focus({ preventScroll: true });
  };

  useEffect(() => () => unlock.current?.(), []);

  const changeStep = (next: boolean) => {
    if (next) setRequestId(crypto.randomUUID()); // one id per checkout, so a retry never doubles the order
    setReviewing(next);
    heading.current?.focus();
  };

  const wrapFocus = (event: KeyboardEvent<HTMLDialogElement>) => {
    if (event.key !== 'Tab') return;
    const controls = event.currentTarget.querySelectorAll<HTMLElement>(
      'button:not([disabled]), a[href], input, select, textarea',
    );
    const first = controls[0];
    const last = controls[controls.length - 1];
    if ((event.shiftKey && document.activeElement === first) || (!event.shiftKey && document.activeElement === last)) {
      event.preventDefault();
      (event.shiftKey ? last : first)?.focus();
    }
  };

  return (
    <>
      <button
        ref={trigger}
        type="button"
        aria-label={`Shopping bag, ${itemCount}`}
        aria-haspopup="dialog"
        aria-controls="shopping-bag"
        className={`absolute left-4 top-4 inline-flex h-11 min-w-11 items-center justify-center gap-1 rounded-full text-cocoa transition-colors hover:text-ember lg:left-8 ${focus}`}
        onClick={open}
      >
        <svg
          aria-hidden="true"
          width="19"
          height="19"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M5 8h14l1 13H4L5 8Z" />
          <path d="M9 9V6a3 3 0 0 1 6 0v3" />
        </svg>
        <span aria-hidden="true" className="text-xs tabular-nums">
          {count > 0 && count}
        </span>
      </button>

      <dialog
        ref={dialog}
        id="shopping-bag"
        aria-labelledby="shopping-bag-heading"
        onCancel={(event) => {
          event.preventDefault();
          close();
        }}
        onClose={restore}
        onClick={(event) => {
          if (event.target === event.currentTarget) close();
        }}
        onKeyDown={wrapFocus}
        className={`${styles.drawer} fixed inset-y-0 left-0 right-auto m-0 h-[100dvh] max-h-none w-[min(100%,28rem)] max-w-none overflow-hidden bg-shell text-left text-cocoa`}
      >
        <div className="flex h-full flex-col">
          <div className="flex shrink-0 items-start justify-between gap-3 border-b border-cocoa/15 px-6 pb-5 pt-7 sm:px-8">
            <div>
              <h2
                ref={heading}
                tabIndex={-1}
                id="shopping-bag-heading"
                className="font-serif text-3xl font-black tracking-tight"
              >
                {placed ? 'Order placed' : atCheckout ? 'Checkout' : 'Shopping bag'}
              </h2>
              <p aria-live="polite" className="mt-2 text-sm text-cocoa/75">
                {itemCount}
              </p>
            </div>
            <button
              ref={closeButton}
              type="button"
              aria-label="Close shopping bag"
              onClick={close}
              className={`grid h-11 w-11 shrink-0 place-items-center rounded-full border border-cocoa/25 text-lg transition-colors hover:bg-cocoa hover:text-shell ${focus}`}
            >
              <span aria-hidden="true">×</span>
            </button>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-6 sm:px-8">
            {placed ? (
              <div className="py-10" role="status">
                <p className="font-serif text-2xl">Thank you. Order {placed.number} is in.</p>
                <p className="mt-3 text-sm leading-relaxed text-cocoa/75">
                  Pick it up {placed.pickupLabel}. Pay {formatAUD(placed.totalCents)} at the counter when you collect. A
                  confirmation has gone to the team; call us if anything changes.
                </p>
                <ul className="mt-6 divide-y divide-cocoa/15 text-sm">
                  {placed.lines.map((line, i) => (
                    <li key={i} className="flex justify-between gap-3 py-2">
                      <span>
                        {line.quantity} × {line.name}
                        {line.variant ? ` (${line.variant})` : ''}
                      </span>
                      <span className="tabular-nums">{formatAUD(line.lineCents)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : lines.length === 0 ? (
              <div className="py-10">
                <p className="font-serif text-xl">Your bag is empty.</p>
                <p className="mt-2 text-sm text-cocoa/75">Add something from the menu to start your order summary.</p>
              </div>
            ) : (
              <ul className="divide-y divide-cocoa/15">
                {lines.map((line) => {
                  const label = line.variant ? `${line.name}, ${line.variant}` : line.name;
                  const onRemove = () => closeButton.current?.focus({ preventScroll: true });
                  return (
                    <li key={line.key} className="py-5">
                      <div className="flex items-baseline justify-between gap-3">
                        <h3 className="font-serif text-lg font-medium leading-snug">{line.name}</h3>
                        <span className="shrink-0 text-sm font-medium tabular-nums">
                          <span className="sr-only">Item total </span>
                          {formatAUD(line.priceCents * line.quantity)}
                        </span>
                      </div>
                      {line.variant && <p className="mt-1 text-sm text-cocoa/75">{line.variant}</p>}
                      {atCheckout ? (
                        <p className="mt-2 text-sm text-cocoa/75">Quantity {line.quantity}</p>
                      ) : (
                        <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3">
                          <QuantityControl
                            label={label}
                            quantity={line.quantity}
                            onChange={(delta) => change(line.key, delta)}
                            onEmpty={onRemove}
                          />
                          <button
                            type="button"
                            aria-label={`Remove ${label}`}
                            className={`min-h-9 rounded-sm px-1 text-xs underline underline-offset-4 transition-colors hover:text-ember ${focus}`}
                            onClick={() => {
                              onRemove();
                              remove(line.key);
                            }}
                          >
                            Remove
                          </button>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
            {atCheckout && !placed && (
              <CheckoutForm
                lines={lines}
                requestId={requestId}
                onBusy={setPlacing}
                onPlaced={(order) => {
                  setPlaced(order);
                  setReviewing(false);
                  clear();
                  heading.current?.focus();
                }}
              />
            )}
          </div>

          <div className="shrink-0 space-y-4 border-t border-cocoa/15 px-6 pb-6 pt-5 sm:px-8">
            {lines.length > 0 && (
              <>
                <div className="flex items-baseline justify-between gap-3">
                  <span className="font-serif text-lg font-medium">{atCheckout ? 'Order subtotal' : 'Subtotal'}</span>
                  <output aria-label="Subtotal in Australian dollars" className="font-semibold tabular-nums">
                    {formatAUD(subtotal)} AUD
                  </output>
                </div>
                {atCheckout ? (
                  <section
                    aria-labelledby="checkout-payment-heading"
                    className="space-y-3 rounded-lg border border-cocoa/15 bg-[#fffaf2] p-4"
                  >
                    <h3 id="checkout-payment-heading" className="font-serif text-lg font-medium">
                      Payment
                    </h3>
                    <p className="text-sm leading-relaxed text-cocoa/75">
                      Pay at the counter when you collect. Online card payment is coming soon.
                    </p>
                    <button
                      type="submit"
                      form="checkout-form"
                      aria-disabled={placing}
                      className={buttonClass({ size: 'sm', className: `w-full ${placing ? 'opacity-60' : ''}` })}
                    >
                      {placing ? 'Placing order…' : `Place order · ${formatAUD(subtotal)}`}
                    </button>
                  </section>
                ) : (
                  <button
                    type="button"
                    className={buttonClass({ size: 'sm', className: 'w-full' })}
                    onClick={() => changeStep(true)}
                  >
                    Checkout
                  </button>
                )}
              </>
            )}
            {placed ? (
              <button type="button" className={buttonClass({ size: 'sm', className: 'w-full' })} onClick={close}>
                Done
              </button>
            ) : atCheckout ? (
              <button
                type="button"
                className={buttonClass({ variant: 'outline', size: 'sm' })}
                onClick={() => changeStep(false)}
              >
                Back to bag
              </button>
            ) : pathname === '/menu/' || pathname === '/menu' ? (
              <button type="button" className={buttonClass({ variant: 'outline', size: 'sm' })} onClick={close}>
                Continue Shopping
              </button>
            ) : (
              <ButtonLink href="/menu/" variant="outline" size="sm" onClick={close}>
                Continue Shopping
              </ButtonLink>
            )}
          </div>
        </div>
      </dialog>
    </>
  );
}
