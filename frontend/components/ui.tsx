"use client";
import { useState } from "react";

export function Logo({ large = false }: { large?: boolean }) {
  return (
    <picture className={"logo" + (large ? " logo-lg" : "")}>
      <source media="(prefers-color-scheme: dark)"
        srcSet="https://pluralpublic.blob.core.windows.net/website/images/pluralwhite.png" />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="https://plural.health/logo.webp" alt="Plural Health" />
    </picture>
  );
}

export function SectionHeader({ n, title, note }: { n: number; title: string; note?: string }) {
  return (
    <div className="sec">
      <b>{n} · {title}</b>
      {note ? <i>{note}</i> : null}
    </div>
  );
}

export function Spine({ stage }: { stage: number }) {
  // 0 drafted, 1 checked, 2 yours, 3 posted, 4 measured
  const cls = (i: number) =>
    i < stage ? "done" : i === stage ? "on" : i === 4 ? "auto" : "";
  return (
    <>
      <div className="spine">
        {[0, 1, 2, 3, 4].map((i) => <span key={i} className={cls(i)} />)}
      </div>
      <div className="spine-l">
        <span>Drafted</span><span>Checked</span><b>Yours</b><span>Posted</span><em>Measured</em>
      </div>
    </>
  );
}

/** A multi-select reason picker, scoped to what is being rejected. */
export function Codes({ codes }: { codes: string[] }) {
  const [on, setOn] = useState<Record<string, boolean>>({});
  return (
    <div className="codes">
      {codes.map((c) => (
        <button key={c} className="code" aria-pressed={!!on[c]}
          onClick={() => setOn((s) => ({ ...s, [c]: !s[c] }))}>{c}</button>
      ))}
    </div>
  );
}

/** Campaign selector chips (console). */
export function CampaignTabs({ names }: { names: string[] }) {
  const [active, setActive] = useState(0);
  return (
    <div className="camps" role="group" aria-label="Campaign">
      {["Everything", ...names].map((n, i) => (
        <button key={n} className="camp" aria-pressed={i === active} onClick={() => setActive(i)}>{n}</button>
      ))}
    </div>
  );
}

/** Product lifecycle select (products table). */
export function StatusSelect({ value }: { value: string }) {
  const [v, setV] = useState(value);
  return (
    <select className="field" style={{ padding: "7px 10px", fontSize: 13 }} value={v}
      onChange={(e) => setV(e.target.value)}>
      {["Live", "Building", "Designed", "Retired"].map((o) => <option key={o}>{o}</option>)}
    </select>
  );
}

/** A yes/no or on/off toggle button that reflects its state. */
export function Toggle({ children, on: initial = false, yesNo = false, className = "btn btn-sm btn-go tog" }:
  { children?: React.ReactNode; on?: boolean; yesNo?: boolean; className?: string }) {
  const [on, setOn] = useState(initial);
  const label = yesNo ? (on ? "Yes" : "No") : children;
  return (
    <button className={className} aria-pressed={on} onClick={() => setOn((v) => !v)}>{label}</button>
  );
}
