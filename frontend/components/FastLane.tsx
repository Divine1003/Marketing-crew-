"use client";
import { useState } from "react";
import { Logo, Spine, Codes } from "./ui";
import { REASON_CODES, type FastLaneCard } from "../lib/api";
import { fastLaneActAction } from "@/app/actions";

/** The fast-lane card. You approve, you post, you paste the link back. One queue, one state.
 *  The card is the real Scout-surfaced reply from this run's chain; Approve/Reject hit the real ledger. */
export default function FastLane({ card }: { card: FastLaneCard | null }) {
  const [showReasons, setShowReasons] = useState(false);
  const [approved, setApproved] = useState(false);
  const [posted, setPosted] = useState(false);
  const [ledgerState, setLedgerState] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!card) {
    return (
      <div className="phone">
        <div className="top"><Logo /></div>
        <p style={{ padding: 24, color: "var(--muted)" }}>
          No fast-lane item surfaced in this run. Scout gates and sorts signals; a reply candidate shows here
          when one passes. Run the chain again with a reply-worthy signal to see one.
        </p>
      </div>
    );
  }

  const cleared = card.gate_state === "pass";
  const onAct = async (action: "approve" | "reject") => {
    setBusy(true);
    try {
      const r = await fastLaneActAction(card.id, action);
      if (r.ok) setLedgerState(r.state ?? null);
      if (action === "approve") setApproved(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="phone">
      <div className="top">
        <Logo />
        <span className={"chip " + (cleared ? "c-green" : "c-amber")}>
          {cleared ? "Cleared by the gate" : "Flagged · needs a look"}
        </span>
      </div>

      <Spine stage={posted ? 3 : 2} />

      <div className="why">
        <b>Why now</b>
        <span>{card.why_now ?? "Surfaced by Scout as worth a reply."}</span>
      </div>

      <div className="src">
        <div className="who">
          <span>Source · {card.audience} · X</span>
          {card.source_url && <a href={card.source_url} target="_blank" rel="noopener">Open the post →</a>}
        </div>
        <div className="q">{card.source_text}</div>
      </div>

      <div className="draft">
        <span className="k">Our draft reply · {card.audience}</span>
        {card.draft}
      </div>

      <div className="meta">
        <span>Reply <span className="num">{card.replies_today}</span> of <span className="num">{card.cap}</span> today</span>
        <span className="chip c-mute">item {card.id}</span>
      </div>
      <div className="meta">
        <span>You are the approver</span>
        {ledgerState
          ? <span className="chip c-green">Ledger: {ledgerState}</span>
          : <span className="chip c-amber">A second approver has to agree too</span>}
      </div>

      <div className="acts">
        <button className="btn btn-go" disabled={approved || busy}
          onClick={() => onAct("approve")}>{approved ? "Approved" : "Approve"}</button>
        <button className="btn" disabled={busy}>Edit</button>
        <button className="btn btn-no" disabled={busy} onClick={() => setShowReasons((s) => !s)}>Reject</button>
      </div>

      {showReasons && (
        <div className="reasons">
          <div className="q">Why are you rejecting this reply?</div>
          <Codes codes={REASON_CODES.reply} />
          <button className="btn btn-sm btn-no" style={{ width: "100%" }} disabled={busy}
            onClick={() => onAct("reject")}>Reject and tell the crew</button>
        </div>
      )}

      {approved && (
        <div className="step2">
          <div className="k">Approved on the ledger. Post it, then paste the link.</div>
          <button className="btn btn-sm" style={{ width: "100%", marginBottom: 8 }}>Copy the reply and open the post →</button>
          <label className="lbl" htmlFor="posturl">Link to your reply</label>
          <input className="field" id="posturl" placeholder="https://x.com/plural_health/status/…" style={{ marginBottom: 8 }} />
          <button className="btn btn-navy" style={{ width: "100%", marginBottom: 6 }} disabled={posted}
            onClick={() => setPosted(true)}>{posted ? "Posted. Thank you." : "I have posted it"}</button>
          <button className="btn btn-sm btn-ghost" style={{ width: "100%" }}>I posted it, I will add the link later</button>
          <p style={{ fontSize: 11.5, color: "var(--muted)", margin: "8px 0 0" }}>
            The link is how we find the post to measure it. Without it, this reply never shows up in the console.
          </p>
        </div>
      )}
    </div>
  );
}
