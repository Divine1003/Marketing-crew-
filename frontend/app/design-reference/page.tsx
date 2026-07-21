import Link from "next/link";
import { SectionHeader } from "@/components/ui";
import SignIn from "@/components/SignIn";
import FastLane from "@/components/FastLane";
import Review from "@/components/Review";
import Console from "@/components/Console";
import Products from "@/components/Products";
import Customers from "@/components/Customers";
import Proposals from "@/components/Proposals";
import People from "@/components/People";
import DesignNotes from "@/components/DesignNotes";
import { api } from "@/lib/api";

export const metadata = { title: "Design reference — Plural crew" };

/** INTERNAL design reference: every screen on one page, as the original interface design showed
 *  them. This is NOT the app — the real, navigable app lives at /fast-lane, /review, /console. */
export default async function DesignReference() {
  const [card, posts, brief] = await Promise.all([api.fastlane.card(), api.review.calendar(), api.review.brief()]);
  return (
    <div className="wrap">
      <div className="refbanner">
        Internal design reference — every screen on one page. This is not the app.
        The real, navigable console is at <Link href="/fast-lane">/fast-lane</Link>.
      </div>

      <p className="kicker">Plural crew</p>
      <h1>Interface design</h1>
      <p className="lede">Mobile first. Green means approved and nothing else. The spine on every card shows what the system knows, including the one step only you can complete.</p>

      <SectionHeader n={1} title="Sign in" note="Reviewers only. No public sign-up." />
      <SignIn />
      <SectionHeader n={2} title="Fast lane" note="You approve. You post. You paste the link back." />
      <FastLane card={card} />
      <SectionHeader n={3} title="Review a post" note="Pictures and words are judged separately. Every reject asks its own question." />
      <Review posts={posts} brief={brief} apiBase={api.artUrl("")} />
      <SectionHeader n={4} title="Console" note="Change on last week, and distance from target." />
      <Console />
      <SectionHeader n={5} title="Products" note="Where it really is, whether we talk about it, and how." />
      <Products />
      <SectionHeader n={6} title="Customers" note="Who uses what, what we may say, and from when." />
      <Customers />
      <SectionHeader n={7} title="Proposals from the crew" note="Agents ask. An admin decides. Nothing else writes here." />
      <Proposals />
      <SectionHeader n={8} title="People" note="Who sees what, and who has to sign off." />
      <People />

      <div className="sec"><b>Design notes</b></div>
      <DesignNotes />
    </div>
  );
}
