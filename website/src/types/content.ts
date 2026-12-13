import type { Hours } from '@/lib/hours';

/** Website content served by Django (GET /api/content/), edited in Admin → Website. */

export interface NewsPost {
  id: string;
  title: string;
  kind: 'news' | 'event' | 'offer' | 'press';
  kindLabel: string;
  excerpt: string;
  body: string[];
  publishedAt: string;
  dateLabel: string;
  pinned: boolean;
  image: { url: string; alt: string } | null;
  link: { url: string; label: string } | null;
}

export interface LoyaltyMilestone {
  at: number;
  title: string;
  value: string | null;
}

export interface Loyalty {
  active: boolean;
  name: string;
  stampsRequired: number;
  stampRule: string;
  minSpend: string | null;
  reward: { title: string; value: string | null };
  milestones: LoyaltyMilestone[];
  expiryDays: number | null;
  howItWorks: string[];
  terms: string[];
}

export interface ContentSnapshot {
  text: Record<string, string>;
  hours: Hours[];
  news: NewsPost[];
  loyalty: Loyalty;
}
