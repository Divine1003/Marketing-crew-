import FastLane from "@/components/FastLane";
import { api } from "@/lib/api";

export const metadata = { title: "Fast lane — Plural crew" };

// The mobile approval queue: the one screen a person opens on their phone. The card shown is the real
// Scout-surfaced reply from this run's chain (surfaces/fastlane), fetched from the crew backend.
export default async function FastLanePage() {
  const card = await api.fastlane.card();
  return (
    <>
      <div className="applead">
        <p className="kicker">Fast lane</p>
        <h1>Approve, post, paste the link</h1>
      </div>
      <FastLane card={card} />
    </>
  );
}
