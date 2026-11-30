// Prebuild: copy the website content from Django (GET /api/content/: page text, news posts and the
// loyalty programme) into src/data/content-snapshot.json, so the static pages ship with the wording
// staff set in the admin. If the API cannot be reached, the build keeps the existing snapshot.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const target = `${root}src/data/content-snapshot.json`;
const envFile = `${root}.env.local`;

if (!process.env.NEXT_PUBLIC_API_BASE_URL && existsSync(envFile)) process.loadEnvFile(envFile);
const api = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, '');

const isObj = (v) => typeof v === 'object' && v !== null && !Array.isArray(v);
const valid = (data) =>
  isObj(data) &&
  isObj(data.text) &&
  Object.values(data.text).every((v) => typeof v === 'string') &&
  Array.isArray(data.news) &&
  isObj(data.loyalty) &&
  Number.isInteger(data.loyalty.stampsRequired);

async function pull(attempts = 2) {
  for (let i = 1; i <= attempts; i++) {
    try {
      // A sleeping free Render service can take close to a minute to answer.
      const response = await fetch(`${api}/api/content/`, { signal: AbortSignal.timeout(75_000) });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (!valid(data)) throw new Error('unexpected response shape');
      return data;
    } catch (error) {
      console.warn(`[content] attempt ${i}/${attempts} failed: ${error.message}`);
    }
  }
  return null;
}

if (!api) {
  console.warn('[content] NEXT_PUBLIC_API_BASE_URL is not set; using the existing content snapshot.');
} else {
  const data = await pull();
  if (!data) {
    console.warn(`[content] could not load ${api}/api/content/; using the existing content snapshot.`);
  } else {
    const { text, news, loyalty } = data;
    const next = `${JSON.stringify({ text, news, loyalty }, null, 2)}\n`;
    const current = existsSync(target) ? readFileSync(target, 'utf8') : '';
    if (next === current) console.log('[content] snapshot is up to date.');
    else {
      writeFileSync(target, next);
      console.log(`[content] snapshot updated from ${api}/api/content/.`);
    }
  }
}
