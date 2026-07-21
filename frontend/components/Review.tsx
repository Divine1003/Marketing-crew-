"use client";
import { useState } from "react";
import { Spine, Codes } from "./ui";
import { REASON_CODES, type ReviewPost, type ReviewBrief } from "../lib/api";
import { advance as advanceIdx, recordDecision, isDone, counts, type Decision } from "../lib/reviewNav";

function artNote(p: ReviewPost): string {
  const a = p.art;
  if (a.is_real_scene)
    return "Real Nigerian scene with no cleared photo — Art Director made a type card and queued the photograph to commission (it never generates a real scene).";
  if (a.fell_back_to_type)
    return `Every generated candidate failed the look.md critique (${a.rejected_candidates ?? 0} rejected) — Art Director fell back to a type card.`;
  if (a.kind === "generated" && (a.rejected_candidates ?? 0) > 0)
    return `Art Director rejected ${a.rejected_candidates} candidate(s) on critique, then kept a clean one.`;
  if (a.kind === "generated") return "Art Director generated a candidate and it passed the look.md critique.";
  if (a.kind === "photo") return "A cleared photograph from Drive.";
  return "";
}

/** The weekly review. Real posts from this run's calendar; approving advances to the next one. */
export default function Review({ posts, brief, apiBase }:
  { posts: ReviewPost[]; brief: ReviewBrief | null; apiBase: string }) {
  const [idx, setIdx] = useState(0);
  const [decision, setDecision] = useState<Record<string, Decision>>({});
  const [postReasons, setPostReasons] = useState(false);
  const [textReasons, setTextReasons] = useState(false);
  const [showBrief, setShowBrief] = useState(false);

  if (!posts.length) return <div className="pane"><p style={{ padding: 24 }}>No posts planned this run.</p></div>;

  const done = isDone(idx, posts.length);
  const { approved, rejected } = counts(decision);

  const advance = () => { setPostReasons(false); setTextReasons(false); setIdx(advanceIdx); };
  const decide = (id: string, d: Decision) => { setDecision((s) => recordDecision(s, id, d)); advance(); };

  if (done) {
    return (
      <div className="pane">
        <div className="rvbar"><div className="l">Pack complete · {posts.length} posts</div>
          <button className="btn btn-sm" onClick={() => setIdx(0)}>Back to the start</button></div>
        <div className="rvbody"><div className="rvmain" style={{ gridColumn: "1 / -1" }}>
          <p className="cap" style={{ fontSize: 18 }}>You reached the end of the week&apos;s pack.</p>
          <div className="summary"><span className="t">This session</span>
            <span>{approved} approved · {rejected} rejected · {posts.length - approved - rejected} untouched</span></div>
        </div></div>
      </div>
    );
  }

  const p = posts[idx];
  const chosen = decision[p.id];

  return (
    <div className="pane">
      <div className="rvbar">
        <div className="l">
          Post <span className="num">{p.n}</span> of <span className="num">{p.of}</span> · this week&apos;s pack
          {chosen === "approved" && <span className="chip c-green" style={{ marginLeft: 8 }}>approved</span>}
          {chosen === "rejected" && <span className="chip" style={{ marginLeft: 8, color: "var(--brick)", borderColor: "var(--brick)", background: "var(--brick-bg)" }}>rejected</span>}
        </div>
        <div className="rowacts">
          <button className="btn btn-sm" disabled={idx === 0} onClick={() => setIdx((i) => Math.max(0, i - 1))}>← Prev</button>
          <button className="btn btn-sm btn-go" onClick={() => decide(p.id, "approved")}>Approve the whole post</button>
          <button className="btn btn-sm btn-no" onClick={() => setPostReasons((s) => !s)}>Reject the whole post</button>
          <button className="btn btn-sm" onClick={advance}>Next →</button>
        </div>
      </div>

      {/* jump between posts; colour shows the decision so far */}
      <div className="thumbs" role="group" aria-label="Jump to a post" style={{ padding: "0 14px 12px" }}>
        {posts.map((q, i) => (
          <button key={q.id} className={"th" + (i === idx ? " sel" : "")}
            data-s={decision[q.id] === "approved" ? "accept" : decision[q.id] === "rejected" ? "reject" : "none"}
            title={`${q.day ?? ""} · ${q.platform ?? ""}`} onClick={() => setIdx(i)}>{q.n}</button>
        ))}
      </div>

      {postReasons && (
        <div className="reasons" style={{ margin: "0 14px 14px" }}>
          <div className="q">Why are you rejecting this post?</div>
          <Codes codes={REASON_CODES.post} />
          <button className="btn btn-sm btn-no" onClick={() => decide(p.id, "rejected")}>Reject and move on</button>
        </div>
      )}

      <div className="rvbody">
        {/* the picture — a labelled placeholder, not real generated art */}
        <div className="slides">
          <img src={apiBase + p.art.image_url} alt={p.art.alt ?? "placeholder artwork"}
            style={{ width: "100%", borderRadius: 12, display: "block", aspectRatio: "1 / 1", objectFit: "cover" }} />
          <div style={{ marginTop: 10 }}>
            <span className="chip c-amber">placeholder — no image provider chosen yet</span>
          </div>
          <p style={{ fontSize: 12.5, color: "var(--muted)", margin: "10px 0 0", lineHeight: 1.5 }}>{artNote(p)}</p>
          {p.art.alt && <p style={{ fontSize: 11.5, color: "var(--muted)", margin: "6px 0 0" }}><b>Alt:</b> {p.art.alt}</p>}
        </div>

        <div className="rvmain">
          <div className="chips">
            <span className="chip c-navy">{p.audience === "trade" ? "Trade" : "Public"}</span>
            {p.pillar && <span className="chip c-navy">{p.pillar}</span>}
            <span className="chip c-mute">{p.platform}</span>
            {p.day && <span className="chip c-mute">{p.day}</span>}
            {p.link_placement && p.link_placement !== "none" && <span className="chip c-mute">link: {p.link_placement}</span>}
            <span className={"chip " + (p.gate_state === "pass" ? "c-green" : "c-amber")}>
              {p.gate_state === "pass" ? "Cleared by the gate" : "Needs the gate"}
            </span>
          </div>

          <Spine stage={2} />

          <p className="cap">{p.caption}</p>

          <div className="lin">
            <b>Where this came from:</b> {p.provenance.observation ?? "a Researcher suggestion this run"}
            {p.product && <> · names <b>{p.product}</b></>}
            {p.customer && <> for <b>{p.customer}</b></>}
            {p.provenance.source_url && <> · <a href={p.provenance.source_url} target="_blank" rel="noopener">source</a></>}
          </div>

          <div className="block">
            <div className="k">The words</div>
            <div className="rowacts">
              <button className="btn btn-sm btn-go" onClick={() => decide(p.id, "approved")}>Approve the words</button>
              <button className="btn btn-sm">Suggest an edit</button>
              <button className="btn btn-sm btn-no" onClick={() => setTextReasons((s) => !s)}>Reject the words</button>
            </div>
            <div style={{ marginTop: 10 }}>
              <label className="lbl" htmlFor="txtedit">Your edit, if any</label>
              <textarea className="field" id="txtedit" placeholder="Cut the last sentence. It repeats the one before it." />
            </div>
            {textReasons && (
              <div className="reasons">
                <div className="q">Why are you rejecting the words?</div>
                <Codes codes={REASON_CODES.words} />
              </div>
            )}
          </div>

          <div className="rowacts">
            <button className="btn btn-go" onClick={() => decide(p.id, "approved")}>Approve &amp; next</button>
            <button className="btn btn-ghost" onClick={advance}>Skip for now</button>
          </div>
        </div>
      </div>

      {/* the Researcher's real weekly brief — the whole document, also sent to Telegram as a PDF */}
      {brief && (
        <div style={{ margin: "16px 14px 0", borderTop: "1px solid var(--line, #2a2a3a)", paddingTop: 12 }}>
          <button className="btn btn-sm btn-ghost" onClick={() => setShowBrief((s) => !s)}>
            {showBrief ? "Hide" : "Show"} the Researcher&apos;s weekly brief (week of {brief.week_start})
          </button>
          {showBrief && (
            <div style={{ marginTop: 12 }}>
              {brief.sections.map((s) => (
                <div key={s.title} style={{ marginBottom: 10 }}>
                  <div className="k">{s.title}</div>
                  <ul style={{ margin: "4px 0 0 18px", fontSize: 13.5, lineHeight: 1.5 }}>
                    {s.items.length ? s.items.map((it, i) => <li key={i}>{it}</li>)
                      : <li style={{ color: "var(--muted)" }}>Nothing notable this week.</li>}
                  </ul>
                </div>
              ))}
              {brief.disagreements.map((d, i) => (
                <div key={i} className="lin" style={{ marginTop: 10 }}>
                  <b>Disagreement — {d.topic}</b> (named, not settled)<br />
                  · [{d.source_a}] {d.position_a}<br />
                  · [{d.source_b}] {d.position_b}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
