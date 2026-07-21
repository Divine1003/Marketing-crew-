"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { signOutAction } from "@/app/actions";

const LINKS: [string, string][] = [
  ["/fast-lane", "Fast lane"],
  ["/review", "Review"],
  ["/console", "Console"],
];

/** The persistent top nav. Always visible; every area is one tap away. No role gating. */
export default function Nav() {
  const path = usePathname();
  const active = (href: string) => path === href || path.startsWith(href + "/");
  return (
    <nav className="nav" aria-label="Primary">
      <Link href="/fast-lane" className="brand"><span className="dot" />Plural crew</Link>
      {LINKS.map(([href, label]) => (
        <Link key={href} href={href} className="navlink" aria-current={active(href) ? "page" : undefined}>
          {label}
        </Link>
      ))}
      <form action={signOutAction} style={{ marginLeft: 4 }}>
        <button type="submit" className="navlink" style={{ background: "transparent", cursor: "pointer" }}>Sign out</button>
      </form>
    </nav>
  );
}
