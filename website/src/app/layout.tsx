import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import { PrimaryNav } from '@/components/navigation/PrimaryNav';
import { SiteFooter } from '@/components/layout/SiteFooter';
import { SiteHeader } from '@/components/layout/SiteHeader';
import { BUSINESS, META_DESCRIPTION, SITE_URL } from '@/data/business';
import { MENU } from '@/data/menu';
import { HOURS } from '@/data/siteContent';
import { CartProvider } from '@/features/cart/CartProvider';
import { cmsPhoto } from '@/lib/cmsPhotos';
import '@/styles/globals.css';

const ogPhoto = cmsPhoto('og');
const ogImage = ogPhoto
  ? { url: `${ogPhoto.file}-${ogPhoto.width}.jpg`, width: ogPhoto.width, height: ogPhoto.height }
  : { url: '/og.jpg', width: 1200, height: 630 };

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: { default: 'Lumi Lane · Coffee House & Bar', template: '%s · Lumi Lane' },
  description: META_DESCRIPTION,
  alternates: { canonical: '/' },
  icons: {
    icon: [
      { url: '/favicon.ico', sizes: 'any' },
      { url: '/favicon.svg', type: 'image/svg+xml' },
      { url: '/icon-192.png', type: 'image/png', sizes: '192x192' },
      { url: '/icon-512.png', type: 'image/png', sizes: '512x512' },
    ],
    apple: { url: '/apple-touch-icon.png', sizes: '180x180' },
  },
  openGraph: {
    type: 'website',
    siteName: 'Lumi Lane',
    title: 'Lumi Lane · Coffee House & Bar',
    description: 'All-day brunch, coffee, açai and evening pours on Fosters Rd, Lightsview SA.',
    url: '/',
    locale: 'en_AU',
    images: [ogImage],
  },
  twitter: { card: 'summary_large_image' },
};

// viewportFit "cover" exposes env(safe-area-inset-*) so the floating nav and page padding clear the iOS home bar.
export const viewport: Viewport = {
  themeColor: '#FAEDDD',
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
};

const jsonLd = {
  '@context': 'https://schema.org',
  '@type': 'CafeOrCoffeeShop',
  name: BUSINESS.name,
  url: `${SITE_URL}/`,
  image: `${SITE_URL}${ogImage.url}`,
  telephone: BUSINESS.phone.e164,
  servesCuisine: ['Modern Australian', 'Middle Eastern', 'Coffee'],
  address: {
    '@type': 'PostalAddress',
    streetAddress: BUSINESS.address.street,
    addressLocality: BUSINESS.address.locality,
    addressRegion: BUSINESS.address.region,
    postalCode: BUSINESS.address.postcode,
    addressCountry: BUSINESS.address.country,
  },
  openingHoursSpecification: HOURS.map((h) => ({
    '@type': 'OpeningHoursSpecification',
    dayOfWeek: h.days,
    opens: h.opens,
    closes: h.closes,
  })),
  sameAs: BUSINESS.social.map((s) => s.href),
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-AU" className="scroll-smooth">
      <head>
        <link
          rel="preload"
          href="/fonts/PlayfairDisplay-latin-daeff530.woff2"
          as="font"
          type="font/woff2"
          crossOrigin="anonymous"
        />
        <link
          rel="preload"
          href="/fonts/Archivo-latin-65449f16.woff2"
          as="font"
          type="font/woff2"
          crossOrigin="anonymous"
        />
        <link
          rel="preload"
          href="/fonts/PinyonScript-latin-880fd562.woff2"
          as="font"
          type="font/woff2"
          crossOrigin="anonymous"
        />
        <script
          type="application/ld+json"
          // Static, build-time JSON from our own data module; "<" is escaped so it cannot close the tag.
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
        />
      </head>
      <body className="bg-shell font-sans text-cocoa antialiased">
        <a
          href="#main"
          className="sr-only z-[60] rounded-full bg-cocoa px-5 py-3 text-[11px] uppercase tracking-[0.2em] text-shell focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
        >
          Skip to content
        </a>
        <CartProvider initialMenu={MENU}>
          <SiteHeader />
          {children}
          <SiteFooter />
          <PrimaryNav />
        </CartProvider>
      </body>
    </html>
  );
}
