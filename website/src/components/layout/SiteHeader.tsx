'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useSession } from '@/features/account/api';
import { CartDrawer } from '@/features/cart/CartDrawer';

type Tone = 'top' | 'solid';

const ring =
  'focus:outline-none focus-visible:ring-2 focus-visible:ring-ember focus-visible:ring-offset-2 focus-visible:ring-offset-shell';
const accountLink = `inline-flex min-h-11 items-center rounded-sm px-0.5 font-sans text-[13px] font-normal leading-none tracking-[0.02em] text-cocoa transition-colors duration-200 hover:text-ember ${ring}`;
const signUpLink = `${accountLink} underline decoration-ember decoration-[1.5px] underline-offset-[5px]`;

/** Fixed header. Transparent at the very top of the page, a solid cream bar with a hairline once the page scrolls. */
export function SiteHeader() {
  const [tone, setTone] = useState<Tone>('top');
  const session = useSession();

  useEffect(() => {
    let frame = 0;
    const update = () => {
      frame = 0;
      setTone(window.scrollY > 8 ? 'solid' : 'top');
    };
    const schedule = () => {
      if (!frame) frame = window.requestAnimationFrame(update);
    };
    update();
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    return () => {
      window.removeEventListener('scroll', schedule);
      window.removeEventListener('resize', schedule);
      window.cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <header
      data-tone={tone}
      className="group fixed inset-x-0 top-0 z-40 pb-6 pl-[3.75rem] pr-[7.6rem] pt-6 text-center min-[400px]:px-6 lg:px-10"
    >
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 border-b border-cocoa/10 bg-shell opacity-0 transition-opacity duration-300 ease-lumi group-data-[tone=solid]:opacity-100 motion-reduce:transition-none"
      />
      <Link
        href="/"
        aria-label="Lumi Lane, home"
        className={`font-serif text-[15px] font-medium tracking-[0.24em] text-cocoa transition-colors duration-200 hover:text-ember min-[400px]:text-base min-[400px]:tracking-[0.34em] sm:text-lg ${ring.replace('ring-offset-2', 'ring-offset-4')}`}
      >
        LUMI LANE
      </Link>
      <CartDrawer />
      <nav
        aria-label="Account"
        className="absolute right-4 top-4 flex flex-row items-center gap-x-1.5 sm:gap-x-4 lg:right-9"
      >
        {session ? (
          <Link href="/account/" className={signUpLink}>
            My account
          </Link>
        ) : (
          <>
            <Link href="/login/" className={accountLink}>
              Login
            </Link>
            <span aria-hidden="true" className="text-[13px] leading-none text-cocoa/40 sm:hidden">
              ·
            </span>
            <Link href="/signup/" className={signUpLink}>
              Sign Up
            </Link>
          </>
        )}
      </nav>
    </header>
  );
}
