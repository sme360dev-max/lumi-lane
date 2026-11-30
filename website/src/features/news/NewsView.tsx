'use client';

import { useEffect, useState } from 'react';
import { PageHeader } from '@/components/ui/PageHeader';
import { NEWS_PAGE } from '@/data/content';
import { isNewsList } from '@/features/content/contentData';
import { useLiveContent } from '@/features/content/useLiveContent';
import type { NewsPost } from '@/types/content';

function PostMeta({ post }: { post: NewsPost }) {
  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-semibold uppercase tracking-[0.26em]">
      <span className="text-ember">{post.kindLabel}</span>
      <span aria-hidden="true" className="text-cocoa/25">
        &#10038;
      </span>
      <time dateTime={post.publishedAt} className="text-cocoa/55">
        {post.dateLabel}
      </time>
      {post.pinned && <span className="rounded-full bg-cocoa px-2.5 py-1 text-[9px] text-shell">Featured</span>}
    </p>
  );
}

function PostImage({ post, featured }: { post: NewsPost; featured: boolean }) {
  if (!post.image) return null;
  return (
    <div className="overflow-hidden border border-cocoa/15 bg-cream/40">
      {/* Served by the Django API, already resized to WebP; next/image optimisation is off for the static export. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={post.image.url}
        alt={post.image.alt}
        loading={featured ? 'eager' : 'lazy'}
        decoding="async"
        className={`block w-full object-cover ${featured ? 'aspect-[16/9]' : 'aspect-[4/3]'}`}
      />
    </div>
  );
}

function Body({ paragraphs }: { paragraphs: string[] }) {
  return (
    <div className="mt-5 space-y-5 text-[15px] leading-[1.75] text-cocoa/70">
      {paragraphs.map((p, i) => (
        <p key={i} className="whitespace-pre-line">
          {p}
        </p>
      ))}
    </div>
  );
}

function Post({ post, featured, open }: { post: NewsPost; featured: boolean; open: boolean }) {
  const hasMore = post.body.length > 0;
  return (
    <article
      id={post.id}
      className={`scroll-mt-32 ${featured ? 'grid gap-10 md:grid-cols-[1.25fr_1fr] md:items-center' : 'flex flex-col gap-6'}`}
    >
      <PostImage post={post} featured={featured} />
      <div className={post.image ? '' : 'md:col-span-2 md:mx-auto md:max-w-2xl md:text-center'}>
        <PostMeta post={post} />
        <h2
          className={`mt-4 font-serif font-black leading-[1.08] tracking-tight text-cocoa ${
            featured ? 'text-[clamp(1.8rem,3.6vw,2.8rem)]' : 'text-[clamp(1.35rem,2.4vw,1.8rem)]'
          }`}
        >
          {post.title}
        </h2>
        {post.excerpt && <p className="mt-4 text-[15px] leading-[1.75] text-cocoa/70">{post.excerpt}</p>}

        {hasMore && !post.excerpt && <Body paragraphs={post.body} />}
        {hasMore && post.excerpt && (
          <details className="group mt-4" open={open}>
            <summary className="inline-flex cursor-pointer list-none items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.24em] text-cocoa underline decoration-ember decoration-2 underline-offset-[6px] transition-colors hover:text-ember [&::-webkit-details-marker]:hidden">
              <span className="group-open:hidden">Read more</span>
              <span className="hidden group-open:inline">Show less</span>
            </summary>
            <Body paragraphs={post.body} />
          </details>
        )}

        {post.link && (
          <p className="mt-6">
            <a
              href={post.link.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-block rounded-full border border-cocoa/25 px-7 py-3 text-[10px] font-semibold uppercase tracking-[0.26em] text-cocoa transition-colors hover:border-cocoa hover:bg-cocoa hover:text-shell focus:outline-none focus-visible:ring-2 focus-visible:ring-ember focus-visible:ring-offset-4 focus-visible:ring-offset-shell"
            >
              {post.link.label}
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
          </p>
        )}
      </div>
    </article>
  );
}

/** The News page: built-in posts at once, then the live list from Django when it arrives. */
export function NewsView({ initial }: { initial: NewsPost[] }) {
  const posts = useLiveContent('/api/news/', 'news', isNewsList, initial);
  // A link to /news/#post-id opens that story.
  const [target, setTarget] = useState('');
  useEffect(() => {
    const read = () => setTarget(decodeURIComponent(window.location.hash.slice(1)));
    read();
    window.addEventListener('hashchange', read);
    return () => window.removeEventListener('hashchange', read);
  }, []);
  useEffect(() => {
    if (target) document.getElementById(target)?.scrollIntoView();
  }, [target, posts]);

  const [first, ...rest] = posts;

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader eyebrow={NEWS_PAGE.eyebrow} title={NEWS_PAGE.title}>
        <p className="mx-auto mt-6 max-w-[46ch] text-sm leading-relaxed text-cocoa/65">{NEWS_PAGE.intro}</p>
      </PageHeader>

      {!first ? (
        <p className="mt-20 border-t border-cocoa/10 pt-16 text-center font-serif text-xl italic text-cocoa/60">
          {NEWS_PAGE.empty}
        </p>
      ) : (
        <>
          <div className="mt-16 border-t border-cocoa/10 pt-14">
            <Post post={first} featured open={target === first.id} />
          </div>
          {rest.length > 0 && (
            <div className="mt-20 grid gap-x-14 gap-y-16 border-t border-cocoa/10 pt-14 md:grid-cols-2">
              {rest.map((post) => (
                <Post key={post.id} post={post} featured={false} open={target === post.id} />
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
