import Review from "@/components/Review";
import { api } from "@/lib/api";

export const metadata = { title: "Review — Plural crew" };

// The weekly desktop review. These are the REAL posts from this run's chain: Editor planned the whole
// week's calendar (surfaces/review_screen), and Art Director produced a placeholder image per post
// (no image provider is chosen yet). Approving a post advances to the next one in the pack.
export default async function ReviewPage() {
  const [posts, brief] = await Promise.all([api.review.calendar(), api.review.brief()]);
  return (
    <>
      <div className="applead">
        <p className="kicker">Weekly review</p>
        <h1>Review the week&apos;s pack</h1>
        <p>Pictures and words are judged separately. Approving a post moves you to the next one.</p>
      </div>
      <Review posts={posts} brief={brief} apiBase={api.artUrl("")} />
    </>
  );
}
