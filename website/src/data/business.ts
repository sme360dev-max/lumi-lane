// Venue facts. Phone, address lines and the opening-hours text can be changed in Django admin
// (Admin → Website → Page text → Venue details); the values here are the fallback.
// The structured opening hours (days/opens/closes, used for Google's JSON-LD) stay in code.
// UNVERIFIED: the prototype carries the note "VERIFY LUMI LANE PHONE NUMBER WITH VENUE BEFORE LAUNCH".
import { phoneLinks } from '@/features/content/contentData';
import { t } from './siteContent';

export const SITE_URL = 'https://lumi-lane.vercel.app';

export const BUSINESS = {
  name: 'Lumi Lane',
  tagline: 'Coffee House & Bar',
  address: {
    line1: t('venue.address1', 'Shop 9, 163/169 Fosters Rd,'),
    line2: t('venue.address2', 'Lightsview SA 5085'),
    street: 'Shop 9, 163/169 Fosters Rd',
    locality: 'Lightsview',
    region: 'SA',
    postcode: '5085',
    country: 'AU',
  },
  phone: phoneLinks(t('venue.phone', '0405 555 442')),
  instagramHandle: '@lumilane.adl',
  hours: [
    {
      label: t('venue.hours1.label', 'Monday to Saturday'),
      time: t('venue.hours1.time', '7:00am to 4:00pm'),
      days: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
      opens: '07:00',
      closes: '16:00',
    },
    {
      label: t('venue.hours2.label', 'Sunday'),
      time: t('venue.hours2.time', '8:00am to 4:00pm'),
      days: ['Sunday'],
      opens: '08:00',
      closes: '16:00',
    },
  ],
  social: [
    { id: 'instagram', label: 'Lumi Lane on Instagram', href: 'https://www.instagram.com/lumilane.adl/?hl=en' },
    { id: 'tiktok', label: 'Lumi Lane on TikTok', href: 'https://www.tiktok.com/@lumi.lane' },
    {
      id: 'facebook',
      label: 'Lumi Lane on Facebook',
      href: 'https://www.facebook.com/profile.php?id=61562074355905&mibextid=LQQJ4d',
    },
  ],
  /** Listed in the original footer but linked to "#" — no policy pages exist yet. */
  policies: ['Terms & Conditions', 'Refund Policy', 'Privacy Policy', 'Accessibility Statement'],
} as const;

export type SocialId = (typeof BUSINESS.social)[number]['id'];
