'use client';

// The website's calls to the Django API that need a guest's account: sign up, log in, the account
// page, the Coffee Club card and pickup orders. The website and the API are on different domains, so
// the sign-in is a token kept in this browser and sent in the Authorization header (no cookies).
import { useSyncExternalStore } from 'react';

const SESSION_KEY = 'lumi-lane-session';
const CHANGE_EVENT = 'lumi-lane-session-change';
/** Long enough for the free Render service to wake up. */
const TIMEOUT_MS = 60_000;

export interface ClubCardStatus {
  registrationId: string;
  code: string;
  name: string;
  stamps: number;
  stampsRequired: number;
  rewardsAvailable: number;
  rewardTitle: string;
  bonusNow: string | null;
  active: boolean;
}

export interface OrderSummary {
  number: string;
  status: string;
  statusLabel: string;
  pickupAt: string;
  pickupLabel: string;
  totalCents: number;
  lines: { name: string; variant: string; quantity: number; lineCents: number }[];
}

export interface Account {
  customer: { name: string; email: string; phone: string };
  card: ClubCardStatus | null;
  orders: OrderSummary[];
}

export interface Session {
  token: string;
  name: string;
  email: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

export const apiBase = () => process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, '') ?? '';

// --- Session in this browser -----------------------------------------------------------------

let cached: { raw: string | null; session: Session | null } = { raw: null, session: null };

function readSession(): Session | null {
  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(SESSION_KEY);
  } catch {
    return null;
  }
  if (raw === cached.raw) return cached.session;
  let session: Session | null = null;
  try {
    const value = raw ? JSON.parse(raw) : null;
    if (value && typeof value.token === 'string' && typeof value.name === 'string') session = value;
  } catch {
    session = null;
  }
  cached = { raw, session };
  return session;
}

export function saveSession(session: Session | null) {
  try {
    if (session) window.localStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else window.localStorage.removeItem(SESSION_KEY);
  } catch {
    // Without storage the guest stays signed in for this page only.
  }
  window.dispatchEvent(new Event(CHANGE_EVENT));
}

function subscribe(listener: () => void) {
  window.addEventListener(CHANGE_EVENT, listener);
  window.addEventListener('storage', listener);
  return () => {
    window.removeEventListener(CHANGE_EVENT, listener);
    window.removeEventListener('storage', listener);
  };
}

/** The signed-in guest, or null. Always null during the static render. */
export function useSession(): Session | null {
  return useSyncExternalStore(subscribe, readSession, () => null);
}

export const currentSession = () => (typeof window === 'undefined' ? null : readSession());

// --- Requests ------------------------------------------------------------------------------------

export async function api<T>(path: string, options: { method?: 'GET' | 'POST'; body?: unknown } = {}): Promise<T> {
  const base = apiBase();
  if (!base) throw new ApiError('The booking service is not configured.', 0);
  const session = currentSession();
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';
  if (session) headers.Authorization = `Bearer ${session.token}`;
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      method: options.method ?? (options.body === undefined ? 'GET' : 'POST'),
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    throw new ApiError('We could not reach Lumi Lane. Check your connection and try again.', 0);
  }
  const data = (await response.json().catch(() => ({}))) as { error?: string; errors?: Record<string, string> };
  if (response.status === 401 && session) saveSession(null);
  if (!response.ok) {
    throw new ApiError(data.error ?? 'Something went wrong. Please try again.', response.status, data.errors ?? {});
  }
  return data as T;
}

export function signIn(data: { token: string } & Account) {
  saveSession({ token: data.token, name: data.customer.name, email: data.customer.email });
}

export async function signOut() {
  try {
    await api('/api/account/logout/', { body: {} });
  } catch {
    // Forget the token in this browser either way.
  }
  saveSession(null);
}
