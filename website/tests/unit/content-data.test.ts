// Website wording, news and the loyalty programme live in Django admin; src/data/content-snapshot.json
// is a copy of GET /api/content/. The snapshot must pass the same shape checks as the live API.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { isLoyalty, isNewsList, isSafeUrl, phoneLinks } from '../../src/features/content/contentData.ts';

const snapshot = JSON.parse(readFileSync(new URL('../../src/data/content-snapshot.json', import.meta.url), 'utf8'));

test('snapshot passes the shape checks', () => {
  assert.ok(isNewsList(snapshot.news));
  assert.ok(isLoyalty(snapshot.loyalty));
  assert.ok(Object.values(snapshot.text).every((v) => typeof v === 'string'));
});

test('a stamp card needs 2 to 30 stamps', () => {
  assert.equal(isLoyalty({ ...snapshot.loyalty, stampsRequired: 1 }), false);
  assert.equal(isLoyalty({ ...snapshot.loyalty, stampsRequired: 8 }), true);
});

test('news links and images must be http(s)', () => {
  const post = {
    id: 'a',
    title: 'A',
    kind: 'news',
    kindLabel: 'News',
    excerpt: '',
    body: [],
    publishedAt: '2026-11-30',
    dateLabel: '30 November 2026',
    pinned: false,
    image: null,
    link: { url: 'javascript:alert(1)', label: 'x' },
  };
  assert.equal(isNewsList([post]), false);
  assert.equal(isNewsList([{ ...post, link: { url: 'https://example.com', label: 'x' } }]), true);
  assert.equal(isSafeUrl('data:image/png;base64,x'), false);
});

test('phone links come from the digits', () => {
  assert.deepEqual(phoneLinks('0405 555 442'), {
    display: '0405 555 442',
    href: 'tel:0405555442',
    e164: '+61405555442',
  });
  assert.equal(phoneLinks('+61 8 1234 5678').e164, '+61812345678');
});
