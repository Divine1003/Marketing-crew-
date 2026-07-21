"use server";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { SESSION_COOKIE, getSession } from "@/lib/session";
import { api } from "@/lib/api";

/**
 * Send a sign-in link. This is the real magic-link SEND step (console/auth.issue_magic_link): only a
 * known, admin-added person gets a link. Locally there is no email, so the backend prints the link to
 * its terminal (Track 0: email delivery not set up). The person clicks that link, which lands on
 * /auth/callback and does the real VERIFY. We do NOT set the session here — the sign-in check is not
 * bypassed. After sending we return to /login with a "check the terminal" note.
 */
export async function signInAction(formData: FormData) {
  const email = String(formData.get("email") ?? "").trim();
  if (!email) redirect("/login");
  const r = await api.auth.sendLink(email);      // no public sign-up; admin-added people only
  if (!r.ok) redirect("/login?error=unknown");   // unknown email is refused, not signed up
  redirect("/login?sent=1");
}

/** Sign out: drop the session and return to /login. */
export async function signOutAction() {
  (await cookies()).delete(SESSION_COOKIE);
  redirect("/login");
}

/**
 * Fast-lane approve / reject on the real ledger (surfaces/fastlane.act via the crew backend). The
 * signed-in reviewer acts as the first approver. Returns the item's new state so the card can show it.
 */
export async function fastLaneActAction(itemId: string, action: "approve" | "reject" | "edit", newText?: string) {
  const session = await getSession();
  return api.fastlane.act({
    item_id: itemId,
    action,
    by: session?.email ? "@" + session.email.split("@")[0] : "@dare",
    role: "first",
    new_text: newText,
  });
}
