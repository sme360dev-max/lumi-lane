import { existsSync, readFileSync } from 'node:fs';
import type { NextConfig } from 'next';

// Photos uploaded in Django admin, prepared by scripts/fetch-content.mjs (see src/lib/cmsPhotos.ts).
const photos = '.cms/photos.json';

// Static export for Cloudflare Pages. The Django backend is called directly from the browser.
const nextConfig: NextConfig = {
  output: 'export',
  env: { CMS_PHOTOS: existsSync(photos) ? readFileSync(photos, 'utf8') : '{}' },
  trailingSlash: true,
  images: { unoptimized: true },
  reactStrictMode: true,
  devIndicators: false,
  poweredByHeader: false,
};

export default nextConfig;
