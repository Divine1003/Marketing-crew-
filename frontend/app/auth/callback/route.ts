import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { SESSION_COOKIE } from "@/lib/session";

// The magic-link VERIFY landing (console/auth.verify_magic_link). The link the backend printed to its
// terminal points here with ?token=…; we verify it against the crew backend and, if good, set the
// session cookie and land on /fast-lane. A bad/expired/used token bounces back to /login. This is the
// real verify step — the sign-in check is NOT bypassed for local runs.
const BASE = process.env.CREW_API_URL ?? "http://localhost:8787";

export async function GET(req: NextRequest) {
  const token = req.nextUrl.searchParams.get("token") ?? "";
  let session: { email: string; role?: string } | null = null;
  try {
    const res = await fetch(`${BASE}/api/auth/verify?token=${encodeURIComponent(token)}`, { cache: "no-store" });
    if (res.ok) session = (await res.json()).session ?? null;
  } catch {
    session = null;
  }
  if (!session) {
    return NextResponse.redirect(new URL("/login?error=link", req.url));
  }
  const to = NextResponse.redirect(new URL("/fast-lane", req.url));
  to.cookies.set(SESSION_COOKIE, JSON.stringify({ email: session.email }), {
    httpOnly: true, sameSite: "lax", path: "/", maxAge: 60 * 60 * 8,
  });
  return to;
}
