import SignIn from "@/components/SignIn";

export const metadata = { title: "Sign in — Plural crew" };

// The only screen viewable without a session. Everything else redirects here until you sign in.
export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ sent?: string; error?: string }>;
}) {
  const sp = await searchParams;
  const notice = sp.sent
    ? { kind: "sent" as const }
    : sp.error === "unknown"
      ? { kind: "unknown" as const }
      : sp.error === "link"
        ? { kind: "link" as const }
        : null;
  return (
    <div className="wrap" style={{ maxWidth: 460, paddingTop: 24 }}>
      <SignIn notice={notice} />
    </div>
  );
}
