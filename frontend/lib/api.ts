// frontend/lib/api.ts — the API-client seam.
//
// Every function here is the ONE place the console talks to the crew. Each calls the local crew
// backend (local/server.py, default http://localhost:8787), which holds the in-memory demo ledger
// driven through the real Scout->Researcher->Editor chain. Each endpoint maps 1:1 to a domain
// operation in Python: console/ (auth, canon, proposals), surfaces/ (review_screen, fastlane,
// friday), dashboard/ (analytics). The data below is REAL domain output, not fixtures.
//
// These functions run server-side (server components / server actions / route handlers), so the
// fetch goes host->host with no browser CORS. Set CREW_API_URL to point elsewhere.

import type {
  Product, Customer, Proposal, Person, ScoreTile, CampaignRow, FunnelStep, RejectScope,
} from "./types";

const BASE = process.env.CREW_API_URL ?? "http://localhost:8787";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`crew backend ${res.status} for ${path}`);
  return (await res.json()) as T;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`crew backend ${res.status} for ${path}`);
  return (await res.json()) as T;
}

// scoped reject vocabularies — each reject asks its own question (surfaces/review_screen.py)
export const REASON_CODES: Record<RejectScope, string[]> = {
  post: ["Does not sound like us", "Says nothing", "Not tied to anything recent", "We have said this",
         "Wrong audience", "Wrong timing", "Too risky", "Trying too hard"],
  words: ["Claim is not approved", "Does not sound like us", "Too long", "Wrong audience", "Says nothing"],
  image: ["Off brand", "Text is unreadable", "Wrong asset", "Misleading", "Shows someone we cannot show"],
  reply: ["Too risky", "Says nothing", "Wrong audience", "Trying too hard", "Not worth a reply"],
};

// The real fast-lane card (Scout-surfaced reply) and review draft (Editor) shapes.
export interface FastLaneCard {
  id: string; audience: string; why_now: string | null; risk_note: string | null;
  gate_state: string; state: string; source_text: string; source_url: string;
  draft: string; replies_today: number; cap: number;
}
export interface PostArt {
  image_url: string; placeholder: boolean; kind: string | null; alt: string | null;
  fell_back_to_type: boolean | null; rejected_candidates: number | null;
  commission_backlog: number | null; is_real_scene: boolean | null;
}
export interface ReviewPost {
  id: string; n: number; of: number; day: string | null;
  audience: string; pillar: string | null; platform: string | null;
  caption: string; why_now: string | null; gate_state: string;
  product: string | null; customer: string | null; link_placement: string | null;
  provenance: { source_url: string | null; observation: string | null };
  art: PostArt;
}
export interface ReviewBrief {
  week_start: string;
  sections: { title: string; items: string[] }[];
  disagreements: { topic: string; position_a: string; source_a: string; position_b: string; source_b: string }[];
}

export const api = {
  auth: {
    // console/auth.issue_magic_link — the backend prints the link to its terminal (no email locally)
    sendLink: (email: string) => post<{ ok: boolean; error?: string }>("/api/auth/send-link", { email }),
  },
  products: {
    list: () => get<Product[]>("/api/products"),                          // console/canon.list_products
    setStatus: (name: string, status: string) =>                         // canon.set_product (admin)
      post<{ ok: boolean }>("/api/products/set-status", { name, status }),
  },
  customers: {
    list: () => get<Customer[]>("/api/customers"),                        // console/canon.list_customers
    add: (c: Partial<Customer>) => post<{ ok: boolean }>("/api/customers/add", c),   // canon.add_customer
  },
  proposals: {
    list: () => get<Proposal[]>("/api/proposals"),                        // console/proposals.list_pending
    approve: (id: string) => post<{ ok: boolean }>("/api/proposals/approve", { id }),
    reject: (id: string) => post<{ ok: boolean }>("/api/proposals/reject", { id }),
  },
  people: {
    list: () => get<Person[]>("/api/people"),                            // console/people.list
    add: (p: Partial<Person>) => post<{ ok: boolean }>("/api/people/add", p),
  },
  console: {
    tiles: () => get<ScoreTile[]>("/api/console/tiles"),                  // dashboard/analytics rollups
    campaigns: () => get<CampaignRow[]>("/api/console/campaigns"),
    funnel: () => get<FunnelStep[]>("/api/console/funnel"),
  },
  fastlane: {
    card: () => get<FastLaneCard | null>("/api/fastlane/card"),           // surfaces/fastlane (Scout reply)
    act: (body: { item_id?: string; action: string; by?: string; role?: string; new_text?: string; posted_url?: string }) =>
      post<{ ok: boolean; state?: string; approvals?: unknown[]; error?: string }>("/api/fastlane/act", body),
  },
  review: {
    post: () => get<ReviewPost | null>("/api/review/post"),               // surfaces/review_screen (first post)
    calendar: () => get<ReviewPost[]>("/api/review/calendar"),            // the full weekly calendar (Editor)
    brief: () => get<ReviewBrief | null>("/api/review/brief"),            // Researcher's weekly brief
  },
  // Placeholder art bytes are served by the backend at /api/art/<id>.png (no image provider yet).
  artUrl: (path: string) => `${BASE}${path}`,
};
