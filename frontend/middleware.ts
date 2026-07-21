import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Sign-in gate for the whole dashboard. No screen is viewable without a session — including
// /design-reference (it renders the same customer/console data, so it is gated like everything else).
// /login is the only public screen. There is NO role check here: presence of a session is the gate,
// and everyone signed in gets the same access.
//
// Cookie name is inlined (middleware runs on the edge runtime and cannot import next/headers).
// Keep it in sync with SESSION_COOKIE in lib/session.ts.
const SESSION_COOKIE = "crew_session";
// /login is the sign-in screen; /auth/callback is the magic-link VERIFY landing (it must be reachable
// while signed out — that is how you become signed in). Everything else needs a session.
const PUBLIC = new Set(["/login", "/auth/callback"]);

export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  const signedIn = Boolean(req.cookies.get(SESSION_COOKIE)?.value);

  // signed out, visiting any gated route -> /login
  if (!signedIn && !PUBLIC.has(pathname)) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    return NextResponse.redirect(url);
  }
  // already signed in, no need to see /login -> the default screen
  if (signedIn && pathname === "/login") {
    const url = req.nextUrl.clone();
    url.pathname = "/fast-lane";
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  // everything except Next internals + static assets
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
