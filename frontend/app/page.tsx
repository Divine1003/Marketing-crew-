import { redirect } from "next/navigation";

// Everyone lands on the most-used screen. No role gating, no per-user landing.
export default function Home() {
  redirect("/fast-lane");
}
