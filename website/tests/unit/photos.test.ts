// Photos uploaded in Django admin are cropped to their place and kept at the sizes the website asks for.
import assert from 'node:assert/strict';
import { mkdtemp, readdir, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import sharp from 'sharp';
// @ts-expect-error plain JavaScript, also run by `npm run build`
import { cropBox, preparePhoto, SLOTS } from '../../scripts/photos.mjs';

test('the crop follows the chosen part of the photo', () => {
  assert.deepEqual(cropBox(2000, 1000, [1, 1], [0, 0.5]), { left: 0, top: 0, width: 1000, height: 1000 });
  assert.deepEqual(cropBox(1000, 2000, [2, 1], [0.5, 1]), { left: 0, top: 1500, width: 1000, height: 500 });
});

test('a small photo is never enlarged and a dish stays transparent', async () => {
  const dir = await mkdtemp(path.join(tmpdir(), 'lumi-photos-'));
  try {
    const meta = { hash: 'a'.repeat(64), focus: [0.5, 0.5], alt: 'x' };
    const image = (background: string) =>
      sharp({ create: { width: 900, height: 700, channels: 4, background } })
        .png()
        .toBuffer();
    const { entry, files } = await preparePhoto('storefront', await image('#802020'), meta, dir);
    assert.deepEqual(entry.widths, [480, 800, 900]);
    assert.equal(entry.height, 675);
    assert.deepEqual((await readdir(dir)).sort(), [...files].sort());

    const circle = '<svg width="400" height="400"><circle cx="200" cy="200" r="200"/></svg>';
    const dish = await sharp(await image('#0000'))
      .composite([{ input: Buffer.from(circle) }])
      .png()
      .toBuffer();
    const cut = await preparePhoto('coffee', dish, meta, dir);
    assert.equal(cut.entry.width, cut.entry.height);
    const file = cut.files.find((name: string) => name.endsWith('.webp'));
    assert.equal((await sharp(await readFile(path.join(dir, file))).stats()).isOpaque, false);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test('the website and the admin have the same places for photos, in the same shapes', async () => {
  const pages = await readFile(new URL('../../../backend/content/pages.py', import.meta.url), 'utf8');
  const listed = pages.slice(pages.indexOf('IMAGES = {')).split(/\r?\n/);
  for (const [slot, spec] of Object.entries<{ ratio?: number[] }>(SLOTS)) {
    const line = listed.find((text) => text.trim().startsWith(`"${slot}":`));
    assert.ok(line, `${slot} is missing from backend/content/pages.py`);
    const shape = spec.ratio ? `"ratio": [${spec.ratio.join(', ')}]` : '_dish(';
    assert.ok(line.includes(shape), `${slot} has another shape there`);
  }
});
