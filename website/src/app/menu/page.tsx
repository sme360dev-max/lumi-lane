import type { Metadata } from 'next';
import { ButtonLink } from '@/components/ui/Button';
import { PageHeader } from '@/components/ui/PageHeader';
import { PageShell } from '@/components/layout/PageShell';
import { MENU_PAGE } from '@/data/content';
import { LiveMenu } from '@/features/menu/LiveMenu';
import '@/features/menu/menu-book.css';

export const metadata: Metadata = {
  title: 'Menu',
  description: 'All-day brunch, açai bowls, coffee & drinks and the Lumi Lane bar list, with prices.',
  alternates: { canonical: '/menu/' },
};

/** A deep link (/menu/#bar, ?q=…, ?item=…) opens the book on load: hide it until it has opened there. */
const PENDING = `(() => {
  const shell = document.currentScript.parentElement;
  const params = new URLSearchParams(location.search);
  if (location.hash.length < 2 && !['q', 'item'].some((key) => params.get(key))) return;
  shell.dataset.menuPending = '';
  setTimeout(() => delete shell.dataset.menuPending, 1800);
})();`;

export default function MenuPage() {
  return (
    <PageShell>
      <div className="lumi-menu mx-auto max-w-6xl" suppressHydrationWarning>
        <script dangerouslySetInnerHTML={{ __html: PENDING }} />
        <PageHeader eyebrow={MENU_PAGE.eyebrow} title={MENU_PAGE.title}>
          <p className="mx-auto mt-6 max-w-[44ch] text-sm leading-relaxed text-cocoa/65">{MENU_PAGE.intro}</p>
        </PageHeader>

        <LiveMenu />

        <section aria-labelledby="menu-cta" className="mt-28 border-t border-cocoa/10 pt-20 text-center">
          <h2
            id="menu-cta"
            className="font-serif text-[clamp(1.8rem,4.4vw,3.2rem)] font-black uppercase tracking-tight text-cocoa"
          >
            {MENU_PAGE.ctaTitle}
          </h2>
          <p className="mt-4 text-sm text-cocoa/65">{MENU_PAGE.ctaText}</p>
          <ButtonLink href="/book/" className="mt-9">
            {MENU_PAGE.ctaLabel}
          </ButtonLink>
        </section>
      </div>
    </PageShell>
  );
}
