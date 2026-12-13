/** Photos uploaded in Django admin (Website content), prepared by scripts/fetch-content.mjs before the build. */
export interface CmsPhoto {
  /** Path without size and extension: `${file}-800.avif`. */
  file: string;
  widths: number[];
  width: number;
  height: number;
  alt: string;
}

// Filled in by next.config.ts at build time.
const photos: Record<string, CmsPhoto> = JSON.parse(process.env.CMS_PHOTOS || '{}');

/** The uploaded photo for this place on the website, or undefined while it shows its own. */
export const cmsPhoto = (slot: string): CmsPhoto | undefined => photos[slot];
