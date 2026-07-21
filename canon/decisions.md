# decisions.md

Canon. Every dispatch inherits this. **Do not reopen a decision here in a dispatch.** If one is wrong, change it
here and say so.

Rows marked **you** need a person. Rows marked **default** stand unless somebody changes them.

---

## 1. What we are building

Plural Health only. Seven agents. **People do all the posting.** No publishing API in version one. An agent that
could post is not built.

Three gate states: block, flag, pass. Block is short and absolute. Flag is surfaced with the risk written on it.
We would rather see something and decline it than never see it.

Two approvers, split by function. The first owns throughput. The second owns risk. **Silence is never approval.**

---

## 2. The six standing answers on what we may say

1. A customer may be named publicly, per customer, with a date added and a date removed. Churn is real.
2. Commentary on a drug or treatment class is allowed. Third person, about the evidence, uncertainty named. Flag,
   plus a second approver.
3. **A medicine's active ingredient may be named. Its brand name is a flag.** Semaglutide is chemistry. Ozempic
   is a trademark.
4. Comparative claims against a named competitor: never.
5. Claims about our platform's money and volume are allowed, when the claim, its evidence and its period are in
   the claims table. Plural may make claims about a ledger. It may not make claims about a body.
6. A named customer may be spotlighted to the public, with consent, carrying no price or drug claim.

---

## 3. Timing

| what | value | who |
|---|---|---|
| Timezone | Africa/Lagos | default |
| Scan hours | 07:00 to 22:00, weekends included | default |
| Scan cadence | mentions every few minutes, news hourly, events daily | default |
| Notification hours | 07:00 to 22:00 | **you** |
| Weekend rota | named, even if it is one person | **you** |
| Friday pack freezes | 17:30 | default |
| Friday notification | 18:00 | default |
| Sunday report | 18:00 | default |
| Fast lane SLA | 30 minutes | **you** |
| Fast lane nudges | 10, 20, 30 minutes, then the second approver by name | default |
| Second approver nudge | 30 minutes, escalate to admin at 2 hours | default |
| Approved and not posted | nudge at 2 hours and 6 hours, expires at 24 | default |
| Daily outbound reply cap | 8 | **you** |
| Revision rounds | 2, then the item dies | default |

**Worth acting on until**, by kind. Not a model's guess.

| kind | window |
|---|---|
| Breaking news | 4 hours |
| Trending hashtag | 24 hours |
| Policy publication | 7 days |
| Evergreen | no expiry |

---

## 4. Platforms

LinkedIn, X, Instagram, Facebook. Handles: `plural-health` on LinkedIn, `@plural_health` on X and Instagram,
`pluralhealth` on Facebook and YouTube.

On X, a post containing a URL costs far more than one without. **Link in the bio or the first reply**, unless a
person approves the spend for that item.

---

## 5. Stack

| what | choice | who |
|---|---|---|
| Host | DigitalOcean droplet | default |
| Database | Managed Postgres 16, pgvector | default |
| Model gateway | LiteLLM. Every model call goes through it | default |
| Agent harness | Claude Agent SDK | default |
| Console | Next.js on the same droplet, sign in by emailed link | default |
| Repo | `~/projects/plural-marketing-crew`. Private. `main` protected. CI from day one | default |
| Secrets | never in the repo. Location recorded in `docs/track-0.md` | default |

Model routing:

| role | model | why |
|---|---|---|
| Guardian, Analyst | the strongest available | judgement, and the gate must not be cheap |
| Researcher, Editor, Responder | a strong general model | writing and reasoning |
| Scout | a cheap model | high volume, low stakes, re-verify before trusting it |
| Vision, for Art Director and Guardian's card pass | Claude vision, same gateway | no new provider |

---

## 6. Pictures

**Text is never drawn by a model.** The compositor renders it from fields Editor supplied. Generated type
misspells Nigerian names, mangles naira figures and invents licence numbers.

Order of preference: a cleared photograph from Drive, then a typography card, then generation. **Never a
generated Nigerian clinical scene.** Commission the photograph, and until it exists, ship the type card.

| what | choice | who |
|---|---|---|
| Default generator | vector first, brand palette enforced | **you** |
| Raster route | one premium model, used only when a brief argues for it | **you** |
| Iteration budget | 4 candidates, 3 rounds, then a type card | default |
| Provenance | every generated asset stores model, prompt and seed | default |
| Rights | a generated asset is `generated`, never `cleared` | default |

A generated person is still a person we cannot account for. Art Director's vision pass checks its own output for
faces, not only Drive's.

Cost is not the axis here. Roughly five hundred images a month is tens of dollars. Optimise for consistency,
provenance and commercial rights.

---

## 7. Analytics

**A scheduled post on our own page needs no link.** The person records the time they scheduled it for. We find
the post afterwards, by reading our own public page or through a read only analytics API once that access lands.
If we cannot find it, we say so and ask, rather than showing a zero.

**A reply needs a link**, because it lives in a stranger's thread. It is pasted at the moment of posting.

Ingestion method: **you**, once Track 0 tells us what access we have. Draft both branches.

Targets are split by audience and never averaged. Trade reaches thousands. Public reaches millions.

---

## 8. Leads

Stored with everything we need, handed to a CRM. Every lead row carries a source and a `deleted_at`, so a
deletion request is a query rather than an excavation. Which CRM: **you**. Until then, export.

---

## 9. Writing

`voice.md` governs words. `look.md` governs pictures. `approved_claims.md` governs facts.

**Our own website is reference, not voice.** It currently says seamless and scalable and uses an em dash. The
crew writes to `voice.md` anyway. The website follows later.

**No em dashes. No oxford commas.** Anywhere.

Dryness is a disposition, not a quota. Editor is dry with trade always. Guardian never blocks a sentence for
having an opinion, for being blunt, or for being dry about a system.

---

## 10. Still open

- Which vector generator, and whether we add a raster route at all.
- Notification hours, weekend rota, fast lane SLA, daily reply cap.
- Analytics ingestion method, once Track 0 answers.
- Which CRM.
- Who approves canon. **It should not be whoever clears the queue at midnight.** Whoever approves a claim decides
  what the company may assert, and that should never happen because a post needed it.
