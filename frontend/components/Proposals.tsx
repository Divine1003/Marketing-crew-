import { api } from "../lib/api";

/** Proposals from the crew. Agents ask; an admin decides; nothing else writes here (console/proposals.py). */
export default async function Proposals() {
  const proposals = await api.proposals.list();
  return (
    <div className="pane">
      <div className="rvbar"><div className="l"><span className="num">{proposals.length}</span> waiting</div></div>
      {proposals.map((p) => (
        <div className="prop" key={p.id}>
          <div className="h"><b>{p.title}</b><span className="chip c-navy">{p.from}</span></div>
          <p style={{ fontSize: 13.5, color: "var(--muted)", margin: "0 0 4px" }}>{p.note}</p>
          <div className="diff">
            {p.remove && <div className="rem">{p.remove}</div>}
            {p.add && <div className="add">{p.add}</div>}
          </div>
          {p.meta.length > 0 && (
            <div className="driveline" style={{ marginBottom: 10 }}>
              {p.meta.map((m, i) => (
                <span key={i} className={i === 0 ? "dchip" : "chip c-mute"}>{m}</span>
              ))}
            </div>
          )}
          <div className="rowacts">
            <button className="btn btn-sm btn-go">Approve{p.title === "Add a claim" ? " the claim" : ""}</button>
            {p.title === "Add a claim" && <button className="btn btn-sm">Edit the wording</button>}
            <button className="btn btn-sm btn-no">Reject</button>
          </div>
        </div>
      ))}
    </div>
  );
}
