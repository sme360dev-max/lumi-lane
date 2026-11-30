'use client';

import { buttonClass } from '@/components/ui/Button';
import { PageHeader } from '@/components/ui/PageHeader';
import { SectionLabel } from '@/components/ui/SectionLabel';
import { REWARDS_PAGE } from '@/data/content';
import { isLoyalty } from '@/features/content/contentData';
import { useLiveContent } from '@/features/content/useLiveContent';
import type { Loyalty } from '@/types/content';

const withValue = (title: string, value: string | null) => (value ? `${title} (up to ${value})` : title);

/** The stamp card as guests hold it: one circle per stamp, bonus treats marked, the reward last. */
function StampCard({ loyalty }: { loyalty: Loyalty }) {
  const bonus = new Map(loyalty.milestones.map((m) => [m.at, m]));
  const stamps = Array.from({ length: loyalty.stampsRequired }, (_, i) => i + 1);
  return (
    <figure
      className="relative mx-auto w-full max-w-xl overflow-hidden rounded-[1.75rem] bg-olive p-7 text-cream shadow-[0_30px_60px_-30px_rgba(28,24,20,0.6)] sm:p-9"
      aria-label={`${loyalty.name} stamp card: ${loyalty.stampsRequired} stamps`}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src="/logo-mark-light.svg"
        alt=""
        aria-hidden="true"
        className="pointer-events-none absolute -right-6 -top-4 h-40 w-auto opacity-[0.14]"
      />
      <figcaption className="relative">
        <p className="font-serif text-2xl font-bold text-shell sm:text-3xl">{loyalty.name}</p>
        <p className="mt-1 text-[10px] font-semibold uppercase tracking-[0.3em] text-cream/70">
          {loyalty.stampsRequired} stamps &middot; {loyalty.reward.title}
        </p>
      </figcaption>
      <ol className="relative mt-7 grid grid-cols-5 gap-3 sm:gap-4">
        {stamps.map((n) => {
          const isReward = n === loyalty.stampsRequired;
          const extra = bonus.get(n);
          const label = isReward
            ? `Stamp ${n}: ${withValue(loyalty.reward.title, loyalty.reward.value)}`
            : extra
              ? `Stamp ${n}: ${withValue(extra.title, extra.value)}`
              : `Stamp ${n}`;
          return (
            <li
              key={n}
              title={label}
              aria-label={label}
              className={`grid aspect-square place-items-center rounded-full text-sm font-semibold ${
                isReward
                  ? 'bg-ember text-shell'
                  : extra
                    ? 'border-2 border-cream bg-cream/15 text-shell'
                    : 'border-2 border-dashed border-cream/45 text-cream/80'
              }`}
            >
              {isReward ? <span aria-hidden="true">&#9733;</span> : n}
            </li>
          );
        })}
      </ol>
    </figure>
  );
}

const SECTION = 'scroll-mt-24 bg-shell px-6 py-24 lg:px-10';

/**
 * The Coffee Club rules, as set in Admin → Website → Loyalty programme: stamps per card, the reward,
 * bonus treats, card expiry, steps and terms. Built into the page at once, then the live copy from Django.
 */
export function ClubProgramme({ initial }: { initial: Loyalty }) {
  const loyalty = useLiveContent('/api/loyalty/', 'loyalty', isLoyalty, initial);

  if (!loyalty.active) {
    return (
      <section id="club-programme" className={SECTION} aria-labelledby="club-programme-title">
        <div className="mx-auto max-w-3xl">
          <PageHeader as="h2" eyebrow={REWARDS_PAGE.eyebrow} title={REWARDS_PAGE.title} />
          <p
            id="club-programme-title"
            className="mt-16 border-t border-cocoa/10 pt-14 text-center font-serif text-xl italic text-cocoa/65"
          >
            {REWARDS_PAGE.inactive}
          </p>
        </div>
      </section>
    );
  }

  const facts = [
    {
      term: 'Earn',
      title: loyalty.stampRule,
      text: loyalty.minSpend ? `Minimum spend ${loyalty.minSpend} per stamp.` : '',
    },
    {
      term: 'Reward',
      title: loyalty.reward.title,
      text: `After ${loyalty.stampsRequired} stamps${loyalty.reward.value ? `, worth up to ${loyalty.reward.value}` : ''}.`,
    },
    {
      term: 'Card',
      title: loyalty.expiryDays ? `Valid for ${loyalty.expiryDays} days` : 'No expiry',
      text: loyalty.expiryDays ? 'From your first stamp.' : 'Your stamps keep until you use them.',
    },
  ];

  return (
    <section id="club-programme" className={SECTION} aria-label={`${loyalty.name}: how it works`}>
      <div className="mx-auto max-w-5xl">
        <PageHeader as="h2" eyebrow={REWARDS_PAGE.eyebrow} title={REWARDS_PAGE.title}>
          <p className="mx-auto mt-6 max-w-[46ch] text-sm leading-relaxed text-cocoa/65">{REWARDS_PAGE.intro}</p>
        </PageHeader>

        <div className="mt-16">
          <StampCard loyalty={loyalty} />
        </div>

        <dl className="mt-20 grid gap-x-12 gap-y-12 border-t border-cocoa/10 pt-14 text-center sm:grid-cols-3">
          {facts.map((f) => (
            <div key={f.term}>
              <dt className="text-[11px] font-semibold uppercase tracking-[0.3em] text-ember">{f.term}</dt>
              <dd className="mt-4 font-serif text-xl leading-snug text-cocoa sm:text-2xl">{f.title}</dd>
              {f.text && <dd className="mt-2 text-[13px] leading-relaxed text-cocoa/60">{f.text}</dd>}
            </div>
          ))}
        </dl>

        {loyalty.milestones.length > 0 && (
          <section className="mt-20 border-t border-cocoa/10 pt-14" aria-labelledby="rewards-bonus">
            <SectionLabel as="h3">
              <span id="rewards-bonus">Treats along the way</span>
            </SectionLabel>
            <ul className="mt-6">
              {loyalty.milestones.map((m) => (
                <li key={m.at} className="flex items-baseline gap-5 border-t border-cocoa/10 py-4">
                  <span className="w-[7rem] shrink-0 text-[11px] uppercase tracking-[0.2em] text-cocoa/55">
                    Stamp {m.at}
                  </span>
                  <span className="text-[15px] font-medium text-cocoa">{withValue(m.title, m.value)}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        <div className="mt-20 grid gap-x-16 gap-y-14 border-t border-cocoa/10 pt-14 md:grid-cols-2">
          {loyalty.howItWorks.length > 0 && (
            <section aria-labelledby="rewards-how">
              <SectionLabel as="h3">
                <span id="rewards-how">How it works</span>
              </SectionLabel>
              <ol className="mt-6 space-y-5">
                {loyalty.howItWorks.map((step, i) => (
                  <li key={i} className="flex gap-5">
                    <span className="font-serif text-2xl leading-none text-ember">
                      {String(i + 1).padStart(2, '0')}
                    </span>
                    <span className="whitespace-pre-line text-[15px] leading-[1.7] text-cocoa/70">{step}</span>
                  </li>
                ))}
              </ol>
            </section>
          )}
          {loyalty.terms.length > 0 && (
            <section aria-labelledby="rewards-terms">
              <SectionLabel as="h3">
                <span id="rewards-terms">The fine print</span>
              </SectionLabel>
              <ul className="mt-6 list-disc space-y-3 pl-5 text-[13px] leading-relaxed text-cocoa/60 marker:text-ember">
                {loyalty.terms.map((term, i) => (
                  <li key={i} className="whitespace-pre-line">
                    {term}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <div className="mt-20 text-center">
          <a href="#join-club" className={buttonClass()}>
            Get your Coffee Club card
          </a>
        </div>
      </div>
    </section>
  );
}
