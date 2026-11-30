// Website wording, news and the loyalty programme are edited in Django admin (Admin → Website).
// content-snapshot.json is a copy of GET /api/content/: `npm run build` refreshes it
// (scripts/fetch-content.mjs) and the static pages are built from it. The text in content.ts and
// business.ts is the fallback for anything missing or left blank in the admin.
import { isLoyalty, isNewsList } from '@/features/content/contentData';
import type { Loyalty, NewsPost } from '@/types/content';
import snapshot from './content-snapshot.json';

const text: Record<string, string> = snapshot.text ?? {};

/** The admin's wording for `key`, or `fallback` when it is missing or blank. */
export function t(key: string, fallback: string): string {
  const value = text[key];
  return typeof value === 'string' && value.trim() ? value.trim() : fallback;
}

/** Paragraphs from a multi-line text (an empty line between paragraphs). */
export function paragraphs(key: string, fallback: string[]): string[] {
  const value = text[key];
  if (typeof value !== 'string' || !value.trim()) return fallback;
  return value
    .replace(/\r\n/g, '\n')
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);
}

const news: unknown = snapshot.news;
const loyalty: unknown = snapshot.loyalty;
if (!isNewsList(news)) throw new Error('src/data/content-snapshot.json has invalid news');
if (!isLoyalty(loyalty)) throw new Error('src/data/content-snapshot.json has an invalid loyalty programme');

export const NEWS: NewsPost[] = news;
export const LOYALTY: Loyalty = loyalty;
