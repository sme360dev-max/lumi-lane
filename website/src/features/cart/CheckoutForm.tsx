'use client';

import { useMemo, useState, type FormEvent } from 'react';
import { HOURS } from '@/data/siteContent';
import { openOn } from '@/lib/hours';
import { ApiError, api, useSession, type OrderSummary } from '@/features/account/api';
import type { CartLine } from './cartData';

/** Pickup is during opening hours (Adelaide time), the last one 15 minutes before close. The API checks the same. */
const LAST_PICKUP_BEFORE_CLOSE = 15;
const LEAD_MINUTES = 20;
const DAYS = 7;

const field =
  'mt-1 w-full appearance-none rounded-none border-b border-cocoa/30 bg-transparent pb-2 pt-2 text-[16px] text-cocoa focus:border-ember focus:outline-none focus-visible:ring-1 focus-visible:ring-ember';
const label = 'block text-[11px] font-semibold uppercase tracking-[0.2em] text-cocoa/75';

/** Today and the time now at the venue, whatever the visitor's own time zone. */
function adelaideNow() {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Australia/Adelaide',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hourCycle: 'h23',
    })
      .formatToParts(new Date())
      .map((p) => [p.type, p.value]),
  );
  return { date: `${parts.year}-${parts.month}-${parts.day}`, minutes: Number(parts.hour) * 60 + Number(parts.minute) };
}

const pad = (n: number) => String(n).padStart(2, '0');
const hhmm = (minutes: number) => `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`;
const timeLabel = (minutes: number) => {
  const h = Math.floor(minutes / 60);
  return `${((h + 11) % 12) + 1}:${pad(minutes % 60)} ${h < 12 ? 'AM' : 'PM'}`;
};

/** Pickup days with their 15-minute slots, from the next possible slot today. */
export function pickupDays() {
  const now = adelaideNow();
  const [y, m, d] = now.date.split('-').map(Number);
  const days: { value: string; label: string; slots: number[] }[] = [];
  for (let offset = 0; offset < DAYS; offset++) {
    const day = new Date(Date.UTC(y!, m! - 1, d! + offset));
    const value = `${day.getUTCFullYear()}-${pad(day.getUTCMonth() + 1)}-${pad(day.getUTCDate())}`;
    const earliest = offset === 0 ? now.minutes + LEAD_MINUTES : 0;
    const slots: number[] = [];
    const open = openOn(HOURS, day.getUTCDay());
    if (!open) continue;
    for (let t = open.opens; t <= open.closes - LAST_PICKUP_BEFORE_CLOSE; t += 15) if (t >= earliest) slots.push(t);
    if (!slots.length) continue;
    const name = new Intl.DateTimeFormat('en-AU', {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      timeZone: 'UTC',
    }).format(day);
    days.push({ value, label: offset === 0 ? `Today, ${name}` : offset === 1 ? `Tomorrow, ${name}` : name, slots });
  }
  return days;
}

interface Props {
  lines: CartLine[];
  requestId: string;
  onPlaced: (order: OrderSummary) => void;
  onBusy: (busy: boolean) => void;
}

/** Contact details and a pickup time. The order is paid at the counter; prices are set by the server. */
export function CheckoutForm({ lines, requestId, onPlaced, onBusy }: Props) {
  const session = useSession();
  const days = useMemo(() => pickupDays(), []);
  const [day, setDay] = useState(days[0]?.value ?? '');
  const slots = days.find((d) => d.value === day)?.slots ?? [];
  const [slot, setSlot] = useState<number | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState('');

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const time = slot ?? slots[0];
    const body = {
      requestId,
      name: String(form.get('name') ?? '').trim(),
      email: String(form.get('email') ?? '').trim(),
      phone: String(form.get('phone') ?? '').trim(),
      notes: String(form.get('notes') ?? '').trim(),
      pickupAt: time === undefined ? '' : `${day}T${hhmm(time)}`,
      lines: lines.map((line) => ({ key: line.key, quantity: line.quantity })),
    };
    const found: Record<string, string> = {};
    if (!body.name) found.name = 'Please tell us your name.';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(body.email)) found.email = 'Enter a valid email address.';
    if ((body.phone.match(/\d/g) ?? []).length < 8) found.phone = 'Enter a valid contact number.';
    if (!body.pickupAt) found.pickupAt = 'Choose a pickup time.';
    setErrors(found);
    if (Object.keys(found).length) {
      setMessage('Please check the highlighted details.');
      return;
    }
    onBusy(true);
    setMessage('Placing your order…');
    try {
      const { order } = await api<{ order: OrderSummary }>('/api/orders/', { body });
      setMessage('');
      onPlaced(order);
    } catch (problem) {
      const apiError = problem instanceof ApiError ? problem : new ApiError('Could not place the order.', 0);
      setErrors(apiError.fields);
      setMessage(apiError.fields.lines ?? apiError.message);
    } finally {
      onBusy(false);
    }
  };

  const error = (name: string) =>
    errors[name] ? (
      <p id={`checkout-${name}-error`} className="mt-1 text-sm text-ember">
        {errors[name]}
      </p>
    ) : null;
  const described = (name: string) => (errors[name] ? `checkout-${name}-error` : undefined);

  return (
    <form id="checkout-form" noValidate onSubmit={submit} className="space-y-5 py-6" aria-label="Pickup details">
      <h3 className="font-serif text-xl font-medium">Pickup details</h3>
      <div>
        <label htmlFor="checkout-name" className={label}>
          Name
        </label>
        <input
          id="checkout-name"
          name="name"
          autoComplete="name"
          maxLength={120}
          defaultValue={session?.name ?? ''}
          aria-invalid={!!errors.name || undefined}
          aria-describedby={described('name')}
          className={field}
        />
        {error('name')}
      </div>
      <div>
        <label htmlFor="checkout-email" className={label}>
          Email
        </label>
        <input
          id="checkout-email"
          name="email"
          type="email"
          autoComplete="email"
          maxLength={254}
          defaultValue={session?.email ?? ''}
          aria-invalid={!!errors.email || undefined}
          aria-describedby={described('email')}
          className={field}
        />
        {error('email')}
      </div>
      <div>
        <label htmlFor="checkout-phone" className={label}>
          Phone
        </label>
        <input
          id="checkout-phone"
          name="phone"
          type="tel"
          autoComplete="tel"
          maxLength={40}
          aria-invalid={!!errors.phone || undefined}
          aria-describedby={described('phone')}
          className={field}
        />
        {error('phone')}
      </div>
      <div className="grid grid-cols-[1.4fr_1fr] gap-4">
        <div>
          <label htmlFor="checkout-day" className={label}>
            Pickup day
          </label>
          <select
            id="checkout-day"
            value={day}
            onChange={(e) => {
              setDay(e.target.value);
              setSlot(null);
            }}
            className={field}
          >
            {days.map((d) => (
              <option key={d.value} value={d.value}>
                {d.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="checkout-time" className={label}>
            Time
          </label>
          <select
            id="checkout-time"
            value={slot ?? slots[0] ?? ''}
            onChange={(e) => setSlot(Number(e.target.value))}
            aria-invalid={!!errors.pickupAt || undefined}
            aria-describedby={described('pickupAt')}
            className={field}
          >
            {slots.map((t) => (
              <option key={t} value={t}>
                {timeLabel(t)}
              </option>
            ))}
          </select>
        </div>
      </div>
      {error('pickupAt')}
      <div>
        <label htmlFor="checkout-notes" className={label}>
          Notes (optional)
        </label>
        <textarea
          id="checkout-notes"
          name="notes"
          rows={2}
          maxLength={1000}
          className={`${field} resize-y`}
          placeholder="Allergies, oat milk, cutlery…"
        />
      </div>
      <p role="status" aria-live="polite" className={message ? 'text-sm text-cocoa' : 'sr-only'}>
        {message}
      </p>
    </form>
  );
}
