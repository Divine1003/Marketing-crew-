import { Fragment } from "react";
import { api } from "../lib/api";
import { Toggle } from "./ui";
import type { Role } from "../lib/types";

const ROLE_CHIP: Record<Role, string> = {
  "Admin": "c-navy", "First approver": "c-green", "Second approver": "c-amber", "Can look only": "c-mute",
};
const ROLE_LABEL: Record<Role, string> = {
  "Admin": "Admin", "First approver": "First approver", "Second approver": "Second approver",
  "Can look only": "Can look, cannot approve",
};

export default async function People() {
  const people = await api.people.list();
  return (
    <div className="pane">
      <div className="rvbar">
        <div className="l">Reviewers</div>
        <div className="rowacts"><button className="btn btn-sm btn-navy">Add someone</button></div>
      </div>
      <table>
        <tbody>
          <tr><th>Person</th><th>Telegram</th><th>Can do</th><th className="n">Waiting on them</th></tr>
          {people.map((p) => (
            <tr key={p.telegram}>
              <td>{p.name}</td>
              <td className="num">{p.telegram}</td>
              {/* Same empty-array guard as Customers: a person with no roles renders a dash, not a crash. */}
              <td>{p.roles.length === 0 ? "—" : p.roles.map((r, i) => (
                <Fragment key={r}>{i > 0 ? " " : ""}<span className={"chip " + ROLE_CHIP[r]}>{ROLE_LABEL[r]}</span></Fragment>
              ))}</td>
              <td className="n num">{p.waitingOnThem}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div style={{ padding: 14, borderTop: "1px solid var(--line)" }}>
        <div className="lbl">Add someone</div>
        <div className="grid2" style={{ marginBottom: 8 }}>
          <input className="field" placeholder="Work email" />
          <input className="field" placeholder="Telegram handle" />
        </div>
        <div className="rowacts" style={{ marginBottom: 10 }}>
          <Toggle className="btn btn-sm tog">Admin</Toggle>
          <Toggle className="btn btn-sm tog" on>First approver</Toggle>
          <Toggle className="btn btn-sm tog">Second approver</Toggle>
          <Toggle className="btn btn-sm tog">Can look only</Toggle>
        </div>
        <button className="btn btn-navy">Send invite</button>
        <p style={{ fontSize: 11.5, color: "var(--muted)", margin: "12px 0 0" }}>Only an admin changes what the crew may say. Keep that separate from whoever clears the queue at night.</p>
      </div>
    </div>
  );
}
