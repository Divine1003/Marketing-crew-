"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const SUB: [string, string][] = [
  ["/console", "Overview"],
  ["/console/people", "People"],
  ["/console/products", "Products"],
  ["/console/customers", "Customers"],
  ["/console/proposals", "Proposals"],
];

/** The console's own sub-nav (admin area). Overview is the monitoring dashboard. */
export default function ConsoleNav() {
  const path = usePathname();
  return (
    <div className="subnav" role="navigation" aria-label="Console">
      {SUB.map(([href, label]) => (
        <Link key={href} href={href} className="navlink" aria-current={path === href ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </div>
  );
}
