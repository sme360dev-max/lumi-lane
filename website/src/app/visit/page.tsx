import type { Metadata } from 'next';
import { PageShell } from '@/components/layout/PageShell';
import { BUSINESS } from '@/data/business';
import { VisitView } from '@/features/visit/VisitView';

export const metadata: Metadata = {
  title: 'Visit Us',
  description:
    `${BUSINESS.address.street}, ${BUSINESS.address.line2}. ` +
    `Opening hours: ${BUSINESS.hours.map((h) => `${h.label} ${h.time}`).join(', ')}.`,
  alternates: { canonical: '/visit/' },
};

export default function VisitPage() {
  return (
    <PageShell>
      <VisitView />
    </PageShell>
  );
}
