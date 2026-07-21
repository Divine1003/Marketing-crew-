import { Logo } from "./ui";
import { signInAction } from "@/app/actions";

type Notice = { kind: "sent" | "unknown" | "link" } | null;

/** Sign in by link. Reviewers only, no public sign-up (console/auth.py). The form submits to the
 *  server action, which asks the crew backend to issue a link. Locally that link is printed to the
 *  backend's terminal (no email set up); clicking it verifies and signs you in. */
export default function SignIn({ notice }: { notice?: Notice }) {
  return (
    <div className="phone">
      <div className="top"><Logo large /></div>
      <form action={signInAction} style={{ padding: "20px 6px 8px" }}>
        <p className="kicker" style={{ marginBottom: 10 }}>Sign in</p>
        <p style={{ fontSize: 14, color: "var(--muted)", margin: "0 0 18px" }}>Use your work email. We will send a link that signs you in.</p>
        {notice?.kind === "sent" && (
          <p style={{ fontSize: 13, color: "var(--green, #1a7f4b)", background: "rgba(26,127,75,.1)", padding: "10px 12px", borderRadius: 8, margin: "0 0 14px" }}>
            Link sent. Locally there is no email — look in the <b>backend terminal window</b> for a line that says
            “SIGN-IN LINK”, and open that link in this browser.
          </p>
        )}
        {notice?.kind === "unknown" && (
          <p style={{ fontSize: 13, color: "var(--brick, #b3261e)", background: "rgba(179,38,30,.1)", padding: "10px 12px", borderRadius: 8, margin: "0 0 14px" }}>
            No account for that email. Only people an admin has added can sign in. Try <b>dare@demo.test</b>.
          </p>
        )}
        {notice?.kind === "link" && (
          <p style={{ fontSize: 13, color: "var(--brick, #b3261e)", background: "rgba(179,38,30,.1)", padding: "10px 12px", borderRadius: 8, margin: "0 0 14px" }}>
            That link was expired or already used. Send a fresh one.
          </p>
        )}
        <label className="lbl" htmlFor="em">Work email</label>
        <input className="field" id="em" name="email" type="email" required placeholder="dare@demo.test" style={{ marginBottom: 12 }} />
        <button className="btn btn-navy" style={{ width: "100%" }} type="submit">Send me a link</button>
        <p style={{ fontSize: 12, color: "var(--muted)", margin: "14px 0 0" }}>Only people an admin has added can sign in.</p>
      </form>
    </div>
  );
}
