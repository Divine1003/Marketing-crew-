import { Fragment } from "react";
import { api } from "../lib/api";
import { Toggle } from "./ui";
import type { ConsentScope } from "../lib/types";

const SCOPES: ConsentScope[] = ["Name", "Logo", "Quote", "Numbers"];

export default async function Customers() {
  const customers = await api.customers.list();
  return (
    <div className="pane">
      <table>
        <tbody>
          <tr><th>Customer</th><th>Since</th><th>Uses</th><th>Name them?</th><th>If yes, we may</th><th>Until</th></tr>
          {customers.map((c) => (
            <tr key={c.name} style={c.state === "Former customer" ? { opacity: 0.62 } : undefined}>
              <td>{c.name}{c.state === "Former customer" && <> <span className="chip c-mute">Former</span></>}</td>
              <td className="num">{c.since}</td>
              {/* A customer with no products yet is valid — render a dash, never .reduce() an empty array. */}
              <td>{c.uses.length === 0 ? "—" : c.uses.map((u, i) => (
                <Fragment key={u.product}>
                  {i > 0 ? " " : ""}
                  <span className={"chip " + (u.mayName ? "c-green" : "c-brick")}>
                    {u.product}{u.note ? ` · ${u.note}` : ""}
                  </span>
                </Fragment>
              ))}</td>
              <td><span className={"chip " + (c.mayName ? "c-green" : "c-brick")}>{c.mayName ? "Yes" : "No"}</span></td>
              <td>{c.mayName
                ? SCOPES.map((s) => <span key={s} className={"chip " + (c.consent[s] ? "c-green" : "c-mute")}>{s}</span>).reduce((a, b) => <>{a} {b}</>)
                : c.mayDescribeUnnamed
                  ? <span className="chip c-amber">May describe without naming</span>
                  : <span className="chip c-brick">Nothing{c.until ? `, from ${c.until}` : ""}</span>}</td>
              <td className="num">{c.until ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div style={{ padding: 14, borderTop: "1px solid var(--line)" }}>
        <div className="lbl">Add a customer</div>
        <div className="grid2" style={{ marginBottom: 8 }}>
          <input className="field" placeholder="Customer name" />
          <input className="field" placeholder="Name we use in posts" />
        </div>
        <div className="grid2" style={{ marginBottom: 10 }}>
          <input className="field" type="date" aria-label="Customer since" />
          <select className="field"><option>Current customer</option><option>Prospect</option><option>Former customer</option></select>
        </div>

        <div className="lbl">Which products do they use?</div>
        <div className="rowacts" style={{ marginBottom: 6 }}>
          <Toggle on>NeoEHR</Toggle>
          <Toggle>NeoInsure</Toggle>
          <Toggle>myNeo Health</Toggle>
          <Toggle>NeoPharmacy</Toggle>
        </div>
        <p style={{ fontSize: 11.5, color: "var(--muted)", margin: "0 0 10px" }}>Each product they use can be named in posts unless you turn it off. A customer may be happy to be named on one and not another.</p>

        <div className="lbl">Can we name them publicly?</div>
        <div className="rowacts" style={{ marginBottom: 6 }}>
          <Toggle on>Yes</Toggle>
          <Toggle className="btn btn-sm tog">May describe them without naming</Toggle>
        </div>
        <p style={{ fontSize: 11.5, color: "var(--muted)", margin: "0 0 12px" }}>If both are off, the crew cannot mention them at all. Careful with the second one. In a sector this small, &quot;a teaching hospital in Abuja&quot; names them.</p>

        <div className="lbl">What may we say about them?</div>
        <div className="rowacts" style={{ marginBottom: 10 }}>
          <Toggle on>Name</Toggle><Toggle on>Logo</Toggle><Toggle>Quote them</Toggle><Toggle>Their numbers</Toggle>
        </div>
        <label className="lbl" htmlFor="howagreed">How did we agree this?</label>
        <input className="field" id="howagreed" placeholder="Agreed on a call with Dr Bello, 3 July. Confirmed by email." style={{ marginBottom: 10 }} />
        <div className="rowacts">
          <button className="btn btn-navy">Add customer</button>
          <button className="btn btn-sm btn-ghost">Add a link, if we have one</button>
        </div>
        <p style={{ fontSize: 11.5, color: "var(--muted)", margin: "12px 0 0" }}>Marking someone a former customer stops every agent naming them from that day. Posts already published stay up.</p>
      </div>
    </div>
  );
}
