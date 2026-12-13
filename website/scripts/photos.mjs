// Prepares the photos uploaded in Django admin (Website content) at the sizes the website shows.
// The places and their shapes are also in backend/content/pages.py (IMAGES); a unit test compares them.
import { readdir } from 'node:fs/promises';
import path from 'node:path';
import sharp from 'sharp';

const CUTOUT = { cutout: true, widths: [480, 800, 1254] };
const PHOTO = [480, 800, 1440];
const WIDE = [...PHOTO, 1920, 2400];

export const SLOTS = {
  og: { ratio: [1200, 630], widths: [1200], jpg: true },
  coffee: CUTOUT,
  choco: CUTOUT,
  food: CUTOUT,
  mezze: CUTOUT,
  burger: CUTOUT,
  'home-story': { ratio: [16, 10], widths: PHOTO },
  'about-breakfast-burger': { ratio: [3, 2], widths: WIDE },
  'about-drink-pour': { ratio: [4, 5], widths: PHOTO },
  'about-cinnamon-scroll': { ratio: [4, 5], widths: PHOTO },
  'about-mezze-share': { ratio: [3, 4], widths: PHOTO },
  'about-chocolate-dessert': { ratio: [4, 5], widths: PHOTO },
  'about-brunch-spread': { ratio: [4, 3], widths: WIDE },
  'about-brunch-plate': { ratio: [2, 1], widths: WIDE },
  storefront: { ratio: [4, 3], widths: [480, 800, 1200] },
};

/** The largest box of this shape inside the photo, placed on the chosen part of it (fx, fy: 0 to 1). */
export function cropBox(width, height, [rw, rh], [fx, fy]) {
  const ratio = rw / rh;
  const w = Math.min(width, Math.round(height * ratio));
  const h = Math.min(height, Math.round(width / ratio));
  return { left: Math.round((width - w) * fx), top: Math.round((height - h) * fy), width: w, height: h };
}

/** A dish is trimmed, then centred on a clear square, like the ones it stands in for. */
async function squareCutout(source) {
  const cut = await sharp(source).trim({ threshold: 1 }).png().toBuffer();
  const { width, height } = await sharp(cut).metadata();
  const side = Math.round(Math.max(width, height) * 1.04);
  return sharp(cut)
    .resize({ width: side, height: side, fit: 'contain', withoutEnlargement: true, background: '#0000' })
    .png()
    .toBuffer();
}

/** Writes one photo at every size (skipping those already there); returns its files and its manifest entry. */
export async function preparePhoto(slot, source, { hash, focus, alt }, dir) {
  const spec = SLOTS[slot];
  const upright = await sharp(source).rotate().png().toBuffer();
  const size = await sharp(upright).metadata();
  const shaped = spec.cutout
    ? await squareCutout(upright)
    : await sharp(upright)
        .extract(cropBox(size.width, size.height, spec.ratio, focus))
        .png()
        .toBuffer();
  const { width, height } = await sharp(shaped).metadata();
  const widths = [...new Set(spec.widths.map((w) => Math.min(w, width)))].sort((a, b) => a - b);
  // the name changes with the photo and with how it is cropped, so browsers can keep it for good
  const name = `${slot}-${hash.slice(0, 10)}-${focus.map((f) => Math.round(f * 100)).join('x')}`;
  const existing = new Set(await readdir(dir).catch(() => []));
  const files = [];
  const write = async (w, ext, encode) => {
    const file = `${name}-${w}.${ext}`;
    files.push(file);
    if (!existing.has(file)) await encode(sharp(shaped).resize({ width: w })).toFile(path.join(dir, file));
  };
  for (const w of widths) {
    if (spec.jpg) {
      await write(w, 'jpg', (image) => image.flatten({ background: '#faeddd' }).jpeg({ quality: 86, mozjpeg: true }));
      continue;
    }
    await write(w, 'avif', (image) => image.avif({ quality: spec.cutout ? 60 : 56, effort: 4 }));
    await write(w, 'webp', (image) => image.webp({ quality: 80, alphaQuality: 90 }));
  }
  const largest = widths.at(-1);
  const entry = { file: `/cms/${name}`, widths, width: largest, height: Math.round((height / width) * largest), alt };
  return { files, entry };
}
