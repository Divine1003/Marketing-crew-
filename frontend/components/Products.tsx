import { api } from "../lib/api";
import { StatusSelect, Toggle } from "./ui";

export default async function Products() {
  const products = await api.products.list();
  return (
    <div className="pane">
      <table>
        <tbody>
          <tr><th>Product</th><th>Where it is</th><th>Talk about it</th><th>Not before</th><th>How to describe it</th></tr>
          {products.map((p) => (
            <tr key={p.name}>
              <td>{p.name}</td>
              <td><StatusSelect value={p.status} /></td>
              <td><Toggle on={p.mayMention} yesNo /></td>
              <td className="num">{p.notBefore ?? "—"}</td>
              <td style={{ color: "var(--muted)" }}>{p.describeAs}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div style={{ padding: 14, borderTop: "1px solid var(--line)", fontSize: 12.5, color: "var(--muted)" }}>
        Talking about something you are still building is allowed. Saying it already works is not. Guardian reads the
        last column and blocks copy that describes a product as further along than it is.
      </div>
    </div>
  );
}
