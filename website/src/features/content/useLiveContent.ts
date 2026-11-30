'use client';

import { useEffect, useState } from 'react';

/** Long enough for the free Render service to wake up. */
const TIMEOUT_MS = 60_000;

/**
 * Starts with the content built into the page, then swaps in the live copy from Django
 * (`path`, e.g. "/api/news/") when it arrives and passes `accept`. If the API is asleep, down or
 * returns something unexpected, the built-in content stays.
 */
export function useLiveContent<T>(path: string, field: string, accept: (v: unknown) => v is T, initial: T): T {
  const [value, setValue] = useState(initial);

  useEffect(() => {
    const api = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, '');
    if (!api) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), TIMEOUT_MS);
    fetch(`${api}${path}`, { signal: controller.signal })
      .then((response) => (response.ok ? response.json() : null))
      .then((data: unknown) => {
        const live = (data as Record<string, unknown> | null)?.[field];
        if (accept(live)) setValue(live);
      })
      .catch(() => {
        // Keep the built-in content.
      })
      .finally(() => window.clearTimeout(timer));
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [path, field, accept]);

  return value;
}
