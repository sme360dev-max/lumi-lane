import type { Metadata } from 'next';
import { PageShell } from '@/components/layout/PageShell';
import { LOYALTY } from '@/data/siteContent';
import { RewardsView } from '@/features/rewards/RewardsView';

export const metadata: Metadata = {
  title: 'Rewards',
  description: 'Lumi Rewards: collect a stamp each visit to Lumi Lane and your reward is on us.',
  alternates: { canonical: '/rewards/' },
};

export default function RewardsPage() {
  return (
    <PageShell>
      <RewardsView initial={LOYALTY} />
    </PageShell>
  );
}
