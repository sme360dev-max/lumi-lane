import type { Metadata } from 'next';
import { PageShell } from '@/components/layout/PageShell';
import { NEWS } from '@/data/siteContent';
import { NewsView } from '@/features/news/NewsView';

export const metadata: Metadata = {
  title: 'News',
  description: 'New dishes, events, offers and stories from Lumi Lane, Lightsview.',
  alternates: { canonical: '/news/' },
};

export default function NewsPage() {
  return (
    <PageShell>
      <NewsView initial={NEWS} />
    </PageShell>
  );
}
