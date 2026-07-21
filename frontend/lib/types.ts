// frontend/lib/types.ts — the shapes the console renders, mirroring the §7 ledger tables.

export type ProductStatus = "Live" | "Building" | "Designed" | "Retired";
export type CustomerState = "Current customer" | "Prospect" | "Former customer";
export type ConsentScope = "Name" | "Logo" | "Quote" | "Numbers";
export type Role = "Admin" | "First approver" | "Second approver" | "Can look only";

export interface Product {
  name: string;
  status: ProductStatus;
  mayMention: boolean;
  notBefore: string | null;      // hold_until
  describeAs: string;            // description_line
}

export interface CustomerProduct {
  product: string;
  mayName: boolean;              // may_name_this for this pairing
  note?: string;                 // e.g. "ended 1 Jul"
}

export interface Customer {
  name: string;
  since: string;
  state: CustomerState;
  uses: CustomerProduct[];
  mayName: boolean;              // master naming gate
  mayDescribeUnnamed: boolean;
  consent: Record<ConsentScope, boolean>;
  until: string | null;
}

export interface Proposal {
  id: string;
  title: string;
  from: string;                  // proposing agent
  note: string;
  add?: string;                  // diff add line
  remove?: string;               // diff remove line
  meta: string[];                // chips
}

export interface Person {
  name: string;
  telegram: string;
  roles: Role[];
  waitingOnThem: number;
}

export interface ScoreTile {
  key: string;
  value: string;
  delta: string;                 // "↑ 14% on last week"
  dir: "up" | "down" | "flat";
  meterPct: number;              // 0..100, capped for display
  over: boolean;                 // met/over target
  target: string;                // "109% of target"
}

export interface CampaignRow {
  name: string;
  posts: number;
  reach: string;
  onLastWeek: string;
  ofTarget: string;
  leads: number;
}

export interface FunnelStep { name: string; pct: number; n: number; confirmed?: boolean; }

// review reason-code vocabularies, scoped per the plan (each reject asks its own question)
export type RejectScope = "post" | "words" | "image" | "reply";
