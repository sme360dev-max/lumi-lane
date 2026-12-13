// Website wording, opening hours, news and the loyalty programme are edited in Django admin (Admin → Website).
// content-snapshot.json is a copy of GET /api/content/: `npm run build` refreshes it
// (scripts/fetch-content.mjs) and the static pages are built from it. The text in content.ts and
// business.ts is the fallback for anything missing or left blank in the admin.
import { isLoyalty, isNewsList } from '@/features/content/contentData';
import { isHours, type Hours } from '@/lib/hours';
import type { Loyalty, NewsPost } from '@/types/content';
import snapshot from './content-snapshot.json';

const text: Record<string, string> = snapshot.text ?? {};

/** The admin's wording for `key`, or `fallback` when it is missing or blank. */
export function t(key: string, fallback: string): string {
  const value = text[key];
  return typeof value === 'string' && value.trim() ? value.trim() : fallback;
}

const hours: unknown = (snapshot as { hours?: unknown }).hours;
/** The weekly opening hours: the footer, the Visit page, Google and the pickup times all come from here. */
export const HOURS: Hours[] = isHours(hours)
  ? hours
  : [
      {
        days: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
        opens: '07:00',
        closes: '16:00',
      },
      { days: ['Sunday'], opens: '08:00', closes: '16:00' },
    ];

const news: unknown = snapshot.news;
const loyalty: unknown = snapshot.loyalty;
if (!isNewsList(news)) throw new Error('src/data/content-snapshot.json has invalid news');
if (!isLoyalty(loyalty)) throw new Error('src/data/content-snapshot.json has an invalid loyalty programme');

export const NEWS: NewsPost[] = news;
export const LOYALTY: Loyalty = loyalty;
