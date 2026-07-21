// frontend/lib/session.ts — the reviewer session (server-side helpers).
//
// A session is the result of a verified magic link (console/auth.verify_magic_link): it says who is
// signed in, nothing more. The cookie is the presence gate; there is NO role in it, because the
// dashboard is not permissioned — everyone signed in sees the same nav and the same default screen.
//
// The cookie NAME is duplicated as a literal in middleware.ts on purpose: middleware runs on the edge
// runtime and cannot import next/headers. Keep the two in sync.

import { cookies } from "next/headers";

export const SESSION_COOKIE = "crew_session";

export interface Session {
  email: string;
}

/** The current session, or null if signed out. */
export async function getSession(): Promise<Session | null> {
  const raw = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!raw) return null;
  try {
    return JSON.parse(raw) as Session;
  } catch {
    return null;
  }
}
