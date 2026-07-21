// frontend/lib/reviewNav.ts — the pure review-queue navigation the Review screen runs on.
//
// The bug this fixes: approving a post used to be a no-op and never moved to the next item. These are
// the exact transitions the buttons call, kept pure so they are testable without a browser.

export type Decision = "approved" | "rejected";
export type DecisionMap = Record<string, Decision>;

/** Move to the next post. Approving OR rejecting a post advances the queue. */
export function advance(idx: number): number {
  return idx + 1;
}

/** Record a decision for a post id, immutably. */
export function recordDecision(state: DecisionMap, id: string, d: Decision): DecisionMap {
  return { ...state, [id]: d };
}

/** True once the reviewer has moved past the last post. */
export function isDone(idx: number, total: number): boolean {
  return idx >= total;
}

/** Approved / rejected tallies for the session summary. */
export function counts(state: DecisionMap): { approved: number; rejected: number } {
  const v = Object.values(state);
  return { approved: v.filter((x) => x === "approved").length, rejected: v.filter((x) => x === "rejected").length };
}
