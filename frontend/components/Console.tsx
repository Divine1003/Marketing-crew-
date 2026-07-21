import { api } from "../lib/api";
import { CampaignTabs } from "./ui";

export default async function Console() {
  const [tiles, campaigns, funnel] = await Promise.all([
    api.console.tiles(), api.console.campaigns(), api.console.funnel(),
  ]);
  return (
    <div className="pane">
      <div className="rvbar">
        <div className="l">This week · 30 Jun to 6 Jul</div>
        <div className="rowacts"><button className="btn btn-sm">Change dates</button></div>
      </div>

      <CampaignTabs names={campaigns.map((c) => c.name)} />

      <div className="tiles">
        {tiles.map((t) => (
          <div className="tile" key={t.key}>
            <div className="k">{t.key}</div>
            <div className="v num">{t.value}</div>
            <div className={"d " + t.dir}>{t.delta}</div>
            <div className={"meter" + (t.over ? " over" : "")}><i style={{ width: `${t.meterPct}%` }} /></div>
            <div className="tgt num">{t.target}</div>
          </div>
        ))}
      </div>

      <div className="attn">
        <div><div className="k">Nobody has opened these</div><div className="v num alarm">2</div></div>
        <div><div className="k">Waiting for you</div><div className="v num">6</div></div>
        <div><div className="k">Waiting on Ife</div><div className="v num">3 <small>· 41 min</small></div></div>
        <div><div className="k">Approved, not yet posted</div><div className="v num alarm">1 <small>· 2h</small></div></div>
      </div>

      <table>
        <caption>By campaign</caption>
        <tbody>
          <tr><th>Campaign</th><th className="n">Posts</th><th className="n">Reach</th><th className="n">On last wk</th><th className="n">Of target</th><th className="n">Leads</th></tr>
          {campaigns.map((c) => (
            <tr key={c.name}>
              <td>{c.name}</td>
              <td className="n">{c.posts}</td>
              <td className="n">{c.reach}</td>
              <td className={"n " + (c.onLastWeek.startsWith("↑") ? "up" : "down")}>{c.onLastWeek}</td>
              <td className="n">{c.ofTarget}</td>
              <td className="n">{c.leads}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="funnel">
        <div className="lbl">Leads, top of funnel</div>
        {funnel.map((f) => (
          <div className="fstep" key={f.name}>
            <span className="nm">{f.name}</span>
            <span className="fb"><i className={f.confirmed ? "g" : ""} style={{ width: `${f.pct}%` }} /></span>
            <span className="n num">{f.n}</span>
          </div>
        ))}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, marginTop: 12, flexWrap: "wrap" }}>
          <span style={{ fontSize: 12.5, color: "var(--muted)" }}>6 are waiting for you to say whether they are leads.</span>
          <button className="btn btn-sm btn-navy">Review 6 possible leads</button>
        </div>
      </div>
    </div>
  );
}
