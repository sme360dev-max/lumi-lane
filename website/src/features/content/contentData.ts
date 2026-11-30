// Shape checks for content coming from the Django API, so a bad or partial response is ignored
// and the content built into the page stays on screen instead of breaking it.
import type { Loyalty, NewsPost } from '@/types/content';

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const isStr = (v: unknown): v is string => typeof v === 'string';
const isStrOrNull = (v: unknown) => v === null || isStr(v);
const isStrList = (v: unknown): v is string[] => Array.isArray(v) && v.every(isStr);
const KINDS = new Set(['news', 'event', 'offer', 'press']);

/** Only http(s) links and images from the API are used. */
export const isSafeUrl = (v: unknown): v is string => isStr(v) && /^https?:\/\//i.test(v);

function isPost(v: unknown): v is NewsPost {
  return (
    isObj(v) &&
    isStr(v.id) &&
    isStr(v.title) &&
    isStr(v.kind) &&
    KINDS.has(v.kind) &&
    isStr(v.kindLabel) &&
    isStr(v.excerpt) &&
    isStrList(v.body) &&
    isStr(v.publishedAt) &&
    isStr(v.dateLabel) &&
    typeof v.pinned === 'boolean' &&
    (v.image === null || (isObj(v.image) && isSafeUrl(v.image.url) && isStr(v.image.alt))) &&
    (v.link === null || (isObj(v.link) && isSafeUrl(v.link.url) && isStr(v.link.label)))
  );
}

export function isNewsList(v: unknown): v is NewsPost[] {
  return Array.isArray(v) && v.every(isPost);
}

export function isLoyalty(v: unknown): v is Loyalty {
  return (
    isObj(v) &&
    typeof v.active === 'boolean' &&
    isStr(v.name) &&
    Number.isInteger(v.stampsRequired) &&
    (v.stampsRequired as number) >= 2 &&
    (v.stampsRequired as number) <= 30 &&
    isStr(v.stampRule) &&
    isStrOrNull(v.minSpend) &&
    isObj(v.reward) &&
    isStr(v.reward.title) &&
    isStrOrNull(v.reward.value) &&
    Array.isArray(v.milestones) &&
    v.milestones.every((m) => isObj(m) && Number.isInteger(m.at) && isStr(m.title) && isStrOrNull(m.value)) &&
    (v.expiryDays === null || Number.isInteger(v.expiryDays)) &&
    isStrList(v.howItWorks) &&
    isStrList(v.terms)
  );
}

/** "0405 555 442" → tel: link and E.164 for an Australian number. */
export function phoneLinks(display: string) {
  const digits = display.replace(/[^\d+]/g, '');
  const e164 = digits.startsWith('+') ? digits : digits.startsWith('0') ? `+61${digits.slice(1)}` : digits;
  return { display, href: `tel:${digits}`, e164 };
}
