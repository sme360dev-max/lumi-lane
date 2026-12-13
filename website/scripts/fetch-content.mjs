// Prebuild: bring the website content from Django (GET /api/content/) into the build.
//   src/data/content-snapshot.json  words, opening hours, news and the loyalty programme (committed: the fallback)
//   .cms/photos.json, public/cms/   the uploaded photos, prepared by photos.mjs (not committed)
//   public/content-version.json     which version this build shows; the admin compares it with its own (not committed)
// If the API cannot be reached, a build on the hosting stops, so the website online keeps its content;
// on your own machine the build goes on with what was pulled last.
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { preparePhoto, SLOTS } from './photos.mjs';

const root = fileURLToPath(new URL('..', import.meta.url));
const target = path.join(root, 'src/data/content-snapshot.json');
const photoDir = path.join(root, 'public/cms');
const photoList = path.join(root, '.cms/photos.json');
const versionFile = path.join(root, 'public/content-version.json');
const envFile = path.join(root, '.env.local');
const nextConfig = path.join(root, 'next.config.ts');

if (!process.env.NEXT_PUBLIC_API_BASE_URL && existsSync(envFile)) process.loadEnvFile(envFile);
const api = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, '');
const onHosting = Boolean(process.env.CF_PAGES || process.env.VERCEL || process.env.CI);

const isObj = (v) => typeof v === 'object' && v !== null && !Array.isArray(v);
const valid = (data) =>
  isObj(data) &&
  isObj(data.text) &&
  Object.values(data.text).every((v) => typeof v === 'string') &&
  Array.isArray(data.news) &&
  isObj(data.loyalty) &&
  Number.isInteger(data.loyalty.stampsRequired);

async function get(url, read, attempts = onHosting ? 4 : 2) {
  for (let i = 1; ; i++) {
    try {
      // A sleeping free Render service can take close to a minute to answer.
      const response = await fetch(url, { signal: AbortSignal.timeout(75_000), cache: 'no-store' });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return await read(response);
    } catch (error) {
      console.warn(`[content] attempt ${i}/${attempts} failed: ${error.message}`);
      if (i >= attempts) throw new Error(`could not load ${url}`);
      await new Promise((resolve) => setTimeout(resolve, 3000));
    }
  }
}

async function pullPhotos(images) {
  mkdirSync(photoDir, { recursive: true });
  const photos = {};
  const keep = new Set();
  for (const [slot, photo] of Object.entries(images)) {
    if (!SLOTS[slot]) continue;
    const source = await get(`${api}${photo.url}`, async (r) => Buffer.from(await r.arrayBuffer()));
    const { files, entry } = await preparePhoto(slot, source, photo, photoDir);
    photos[slot] = entry;
    files.forEach((file) => keep.add(file));
  }
  return { photos, keep };
}

function savePhotos(photos, keep, version) {
  mkdirSync(path.dirname(photoList), { recursive: true });
  mkdirSync(photoDir, { recursive: true });
  for (const file of readdirSync(photoDir)) if (!keep.has(file)) rmSync(path.join(photoDir, file));
  const next = JSON.stringify(photos);
  const changed = (existsSync(photoList) ? readFileSync(photoList, 'utf8') : '{}') !== next;
  writeFileSync(photoList, next);
  // next.config.ts reads the list when it starts; a running `next dev` restarts when that file is touched.
  if (changed && !onHosting) utimesSync(nextConfig, new Date(), new Date());
  writeFileSync(versionFile, JSON.stringify({ version }));
}

if (!api) {
  console.warn('[content] NEXT_PUBLIC_API_BASE_URL is not set; using the existing content snapshot.');
  savePhotos({}, new Set(), '');
} else {
  try {
    const data = await get(`${api}/api/content/`, async (response) => {
      const body = await response.json();
      if (!valid(body)) throw new Error('unexpected response shape');
      return body;
    });
    // Every photo is fetched before the lists are written, so a build never mixes two versions.
    const { photos, keep } = await pullPhotos(data.images ?? {});
    savePhotos(photos, keep, data.version ?? '');
    const { text, hours = [], news, loyalty } = data;
    const next = `${JSON.stringify({ text, hours, news, loyalty }, null, 2)}\n`;
    const current = existsSync(target) ? readFileSync(target, 'utf8').replaceAll('\r\n', '\n') : '';
    if (next === current) console.log('[content] snapshot is up to date.');
    else {
      writeFileSync(target, next);
      console.log(`[content] snapshot updated from ${api}/api/content/.`);
    }
    console.log(
      `[content] version ${data.version || '(all original)'}, ${Object.keys(photos).length} uploaded photos.`,
    );
  } catch (error) {
    if (onHosting) {
      console.error(`[content] ${error.message}. The build stops here, so the website online stays as it is.`);
      process.exit(1);
    }
    console.warn(`[content] ${error.message}; using the content pulled last.`);
  }
}
