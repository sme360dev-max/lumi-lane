'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState, useSyncExternalStore } from 'react';
import { ButtonLink, buttonClass } from '@/components/ui/Button';
import { PageHeader } from '@/components/ui/PageHeader';
import { SectionLabel } from '@/components/ui/SectionLabel';
import { formatAUD } from '@/features/cart/cartData';
import { ApiError, api, signOut, useSession, type Account, type ClubCardStatus } from './api';

const subscribeNothing = () => () => {};

function StampRow({ card }: { card: ClubCardStatus }) {
  const slots = Array.from({ length: card.stampsRequired }, (_, i) => i + 1);
  return (
    <div className="rounded-[1.5rem] bg-olive p-6 text-cream sm:p-8">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="font-serif text-2xl font-bold text-shell">Coffee Club</p>
        <p className="font-mono text-sm tracking-[0.18em] text-cream/80">{card.code}</p>
      </div>
      <ol
        className="mt-6 grid grid-cols-5 gap-3 sm:grid-cols-8"
        aria-label={`${card.stamps} of ${card.stampsRequired} stamps`}
      >
        {slots.map((n) => (
          <li
            key={n}
            className={`grid aspect-square place-items-center rounded-full text-sm font-semibold ${
              n <= card.stamps
                ? 'bg-cream text-olive'
                : n === card.stampsRequired
                  ? 'border-2 border-ember text-ember'
                  : 'border-2 border-dashed border-cream/45 text-cream/70'
            }`}
          >
            {n === card.stampsRequired && n > card.stamps ? <span aria-hidden="true">&#9733;</span> : n}
          </li>
        ))}
      </ol>
      <p className="mt-5 text-sm text-cream/85">
        {card.stamps} of {card.stampsRequired} stamps · {card.rewardTitle} when the card is full.
      </p>
      {card.rewardsAvailable > 0 && (
        <p className="mt-3 inline-block rounded-full bg-ember px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-shell">
          {card.rewardsAvailable} reward{card.rewardsAvailable > 1 ? 's' : ''} ready · show this card at the counter
        </p>
      )}
      {card.bonusNow && <p className="mt-3 text-sm text-shell">Bonus treat at this stamp: {card.bonusNow}</p>}
    </div>
  );
}

/** "My account": the guest's details, Coffee Club card and recent pickup orders. */
export function AccountView() {
  const session = useSession();
  const router = useRouter();
  const [account, setAccount] = useState<Account | null>(null);
  const [problem, setProblem] = useState('');
  // False during the static render, so a signed-in guest never sees the logged-out prompt flash.
  const checked = useSyncExternalStore(
    subscribeNothing,
    () => true,
    () => false,
  );

  useEffect(() => {
    if (!session) return;
    let live = true;
    api<Account>('/api/account/me/')
      .then((data) => live && setAccount(data))
      .catch(
        (error: unknown) =>
          live && setProblem(error instanceof ApiError ? error.message : 'Could not load your account.'),
      );
    return () => {
      live = false;
    };
  }, [session]);

  if (!session) {
    return (
      <div className="mx-auto max-w-xl text-center">
        <PageHeader eyebrow="Lumi Lane membership" title="My account" />
        {checked && (
          <>
            <p className="mt-8 text-sm leading-relaxed text-cocoa/75">
              Log in to see your Coffee Club card and pickup orders.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3">
              <ButtonLink href="/login/">Login</ButtonLink>
              <ButtonLink href="/signup/" variant="outline">
                Sign Up
              </ButtonLink>
            </div>
          </>
        )}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        eyebrow="Lumi Lane membership"
        title={`Hello, ${(account?.customer.name ?? session.name).split(' ')[0]}.`}
      />

      {problem && (
        <p role="alert" className="mt-10 text-center text-sm text-ember">
          {problem}
        </p>
      )}
      {!account && !problem && (
        <p role="status" className="mt-10 text-center text-sm text-cocoa/65">
          Loading your account…
        </p>
      )}

      {account && (
        <div className="mt-14 grid gap-14 md:grid-cols-[1.2fr_1fr]">
          <section aria-labelledby="account-card">
            <SectionLabel as="h2">
              <span id="account-card">Coffee Club card</span>
            </SectionLabel>
            <div className="mt-6">
              {account.card ? (
                <StampRow card={account.card} />
              ) : (
                <div className="border border-cocoa/15 p-6 text-sm leading-relaxed text-cocoa/75">
                  <p>You don&rsquo;t have a Coffee Club card yet.</p>
                  <Link href="/loyalty/#join-club" className={`${buttonClass({ size: 'sm' })} mt-5`}>
                    Get your card
                  </Link>
                </div>
              )}
            </div>
          </section>

          <section aria-labelledby="account-details">
            <SectionLabel as="h2">
              <span id="account-details">Your details</span>
            </SectionLabel>
            <dl className="mt-6 text-[15px]">
              {[
                ['Name', account.customer.name],
                ['Email', account.customer.email],
                ['Phone', account.customer.phone || '—'],
              ].map(([term, value]) => (
                <div key={term} className="flex gap-4 border-t border-cocoa/10 py-3">
                  <dt className="w-20 shrink-0 text-[11px] uppercase tracking-[0.2em] text-cocoa/55">{term}</dt>
                  <dd className="min-w-0 break-words text-cocoa">{value}</dd>
                </div>
              ))}
            </dl>
            <button
              type="button"
              className={`${buttonClass({ variant: 'outline', size: 'sm' })} mt-8`}
              onClick={async () => {
                await signOut();
                router.push('/');
              }}
            >
              Log out
            </button>
          </section>

          <section aria-labelledby="account-orders" className="md:col-span-2">
            <SectionLabel as="h2">
              <span id="account-orders">Pickup orders</span>
            </SectionLabel>
            {account.orders.length === 0 ? (
              <p className="mt-6 text-sm text-cocoa/65">
                No orders yet.{' '}
                <Link href="/menu/" className="underline underline-offset-4 hover:text-ember">
                  Browse the menu
                </Link>
              </p>
            ) : (
              <ul className="mt-6">
                {account.orders.map((order) => (
                  <li key={order.number} className="border-t border-cocoa/10 py-4">
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <p className="font-serif text-lg text-cocoa">
                        Order {order.number} · {order.pickupLabel}
                      </p>
                      <p className="text-sm font-semibold tabular-nums">{formatAUD(order.totalCents)}</p>
                    </div>
                    <p className="mt-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-ember">
                      {order.statusLabel}
                    </p>
                    <p className="mt-2 text-sm text-cocoa/65">
                      {order.lines
                        .map((line) => `${line.quantity} × ${line.name}${line.variant ? ` (${line.variant})` : ''}`)
                        .join(', ')}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
