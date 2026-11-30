import type { Metadata } from 'next';
import { PageShell } from '@/components/layout/PageShell';
import { AccountView } from '@/features/account/AccountView';

export const metadata: Metadata = {
  title: 'My account',
  description: 'Your Lumi Lane account: Coffee Club card and pickup orders.',
  alternates: { canonical: '/account/' },
  robots: { index: false },
};

export default function AccountPage() {
  return (
    <PageShell>
      <AccountView />
    </PageShell>
  );
}
