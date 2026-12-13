// Venue facts. Phone, address, opening hours and social links are changed in Django admin
// (Admin → Website → Website content → Venue details); the values here are the fallback.
// UNVERIFIED: the prototype carries the note "VERIFY LUMI LANE PHONE NUMBER WITH VENUE BEFORE LAUNCH".
import { phoneLinks } from '@/features/content/contentData';
import { hoursLines } from '@/lib/hours';
import { HOURS, t } from './siteContent';

export const SITE_URL = 'https://lumi-lane.vercel.app';

const line1 = t('venue.address1', 'Shop 9, 163/169 Fosters Rd,');
const line2 = t('venue.address2', 'Lightsview SA 5085');
const [, locality, region, postcode] = /^(.+?),? ([A-Z]{2,3}),? (\d{4})$/.exec(line2) ?? [];

export const BUSINESS = {
  name: 'Lumi Lane',
  tagline: 'Coffee House & Bar',
  address: {
    line1,
    line2,
    street: line1.replace(/,$/, ''),
    locality: locality ?? 'Lightsview',
    region: region ?? 'SA',
    postcode: postcode ?? '5085',
    country: 'AU',
  },
  phone: phoneLinks(t('venue.phone', '0405 555 442')),
  instagramHandle: t('venue.instagram_handle', '@lumilane.adl'),
  /** To read: "Monday to Saturday", "7:00am to 4:00pm". */
  hours: hoursLines(HOURS),
  social: [
    {
      id: 'instagram',
      label: 'Lumi Lane on Instagram',
      href: t('venue.instagram', 'https://www.instagram.com/lumilane.adl/?hl=en'),
    },
    { id: 'tiktok', label: 'Lumi Lane on TikTok', href: t('venue.tiktok', 'https://www.tiktok.com/@lumi.lane') },
    {
      id: 'facebook',
      label: 'Lumi Lane on Facebook',
      href: t('venue.facebook', 'https://www.facebook.com/profile.php?id=61562074355905&mibextid=LQQJ4d'),
    },
  ],
  /** Listed in the original footer but linked to "#" — no policy pages exist yet. */
  policies: ['Terms & Conditions', 'Refund Policy', 'Privacy Policy', 'Accessibility Statement'],
} as const;

export type SocialId = (typeof BUSINESS.social)[number]['id'];

export const META_DESCRIPTION = t(
  'meta.description',
  'Lumi Lane is a modern Australian coffee house and bar in Lightsview, Adelaide. All-day brunch with a Middle Eastern accent, specialty coffee, açai bowls and South Australian wine.',
);
