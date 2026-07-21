# approved_claims.md

Canon. Guardian checks every factual sentence against this file. A claim that is not here does not ship, no
matter how well it is written, and no matter that it appears on our own website.

**Nothing in this file is approved yet.** I drafted it from plural.health on 10 July 2026 and rewrote each
claim into Plural's voice. Every row carries a recommendation. An admin approves, edits or strikes each one.
Numbers are left blank on purpose. **A number that is already typed tends to get approved.**

---

## How to read this

Each claim has:

- **id.** PC for a claim about our platform. WC for a claim about the world. CC for a claim about a customer.
- **claim.** The sentence as the crew may write it. Not the website's sentence.
- **type.** *platform* is checked against our own systems and data. *world* is checked against a citation.
- **source.** Where it came from.
- **status.** One of three, and this is my recommendation, not a decision.
  - **safe** to approve as written.
  - **needs evidence** before anyone uses it. Attach the evidence, then approve.
  - **do not use.** Explanation given. Some of these are on the website today.
- **good until.** Every number has a period. A claim about June is not a claim about December.

---

## 1. Platform claims. NeoEHR.

| id | claim | status | note |
|---|---|---|---|
| PC-001 | NeoEHR is an electronic health record system for hospitals and clinics. | safe | Plain description. |
| PC-002 | NeoEHR was built for hospitals in Nigeria, not adapted from software built elsewhere. | safe | Website says designed for Sub-Saharan Africa, not retrofitted. Keep it to Nigeria. It is the stronger claim and the true one. |
| PC-003 | NeoEHR works when the internet is down, and catches up when it comes back. | needs evidence | The website says optimised for online and offline use. **Someone must write down exactly what keeps working offline and what does not.** This is our best public sentence and the one most likely to be tested by a customer. |
| PC-004 | A hospital can start seeing patients on NeoEHR on day one, if it is not migrating old data. | needs evidence | Website says this. Confirm it against a real onboarding. |
| PC-005 | Paper records can be scanned into NeoEHR. Data from another system is migrated with our help. | safe | Descriptive. |
| PC-006 | NeoEHR carries dashboards and reports by department and clinic. | safe | Descriptive. |
| PC-007 | NeoEHR encrypts data with AES-256, uses role based access, keeps access logs and takes regular backups. | needs evidence | Replaces "bank grade encryption", which means nothing. Name the cipher, or say nothing. Confirm each of the four. |
| PC-008 | NeoEHR handles patient records, care coordination and inventory. | safe | Descriptive. |

## 2. Platform claims. NeoInsure.

| id | claim | status | note |
|---|---|---|---|
| PC-020 | NeoInsure is health insurance software for HMOs, private insurers and state social health insurance agencies. | safe | Descriptive. |
| PC-021 | People enrol and renew through USSD, the web, WhatsApp, POS agents and QR codes. | safe | Listed on the site. Confirm all five are live. |
| PC-022 | Someone abroad can pay for or renew a relative's plan in Nigeria. | needs evidence | Confirm which international payment methods actually work today. |
| PC-023 | Employers enrol staff through a corporate portal, and assign benefits per person. | safe | Descriptive. |
| PC-024 | Insurers define provider networks, set a tariff per service, and NeoInsure uses those tariffs when it generates invoices and claims. | safe | Specific, checkable, and the kind of sentence a buyer recognises. |
| PC-025 | Claims are generated automatically after services are delivered, and linked to a pre-authorisation where one exists. | safe | Descriptive. |
| PC-026 | NeoInsure carries fourteen modules, from enrolment and capitation to claims, payments and analytics. | needs evidence | Count them and confirm. Never say "everything you need". |
| PC-027 | NeoInsure grows enrolments, lifts renewals and increases premiums. | **do not use** | Three outcome claims about someone else's business, with no evidence. If we have a customer whose enrolments rose, that is a customer claim with a number and a period. This sentence is a promise. |

## 3. Platform claims. myNeo Health and the patient app.

| id | claim | status | note |
|---|---|---|---|
| PC-040 | Enrollees check what their plan covers, see renewal and claims updates, find providers, view appointments and see prescriptions and test results. | needs evidence | Confirm each item is live. It is a long list and long lists rot. |

## 4. Platform claims. The layer itself.

These are the claims that matter most, because they are the company's actual argument. They are also the ones
most likely to be described carelessly. **Every one of them must be written as patient linked and consented
when it describes data moving between institutions.**

| id | claim | status | note |
|---|---|---|---|
| PC-060 | A prescription written in a hospital reaches the pharmacy. A lab request from a clinic reaches the lab. A result reaches the clinic and the patient. | needs evidence | Confirm which of these three are live today, and for which products. If only some are, say only those. |
| PC-061 | Plural holds one identity for a patient across the whole platform. | needs evidence | This is the foundation of everything above. Write down how it is achieved and what its limits are. |
| PC-062 | Plural maps diagnoses, allergies, lab requests, result components and drugs across SNOMED, ICD and RxNorm, so the same thing means the same thing everywhere. | needs evidence | Confirm which ontologies are actually in production, and for which data types. Partial is fine. Overstated is not. |
| PC-063 | Plural designed for FHIR and chose not to adopt it yet. Today Plural is one platform with linked databases, and FHIR is a cost this market does not need to carry. | safe | This is a position, not a metric. It is also the best trade post available to us. It will be argued with. That is the point. |
| PC-064 | NeoInsure connects insurers to hospitals through NeoEHR, and to patients through myNeo Health. | safe | Descriptive, and it says the platform thesis without a single adjective. |
| PC-065 | Hospitals handled ₦____ in patient transactions across Plural in ________. | needs evidence | The money claim. It is allowed. It needs a figure, a period, and a document behind it. **Do not fill the blank until the document exists.** |
| PC-066 | ____ hospitals and ____ pharmacies use Plural. | needs evidence | Counts, with a date. A target is not an achievement. If the number in the deck is a goal, it does not belong here. |

## 5. Claims about the world

Used in category education and points of view. Checked against a citation, never against our systems.

| id | claim | status | note |
|---|---|---|---|
| WC-001 | Every registered pharmacy in Nigeria displays a licence number. | needs evidence | Cite the PCN rule. This is the spine of a whole public campaign, so get it exactly right. |
| WC-002 | The PCN maintains a public register of licensed pharmacies. | needs evidence | Cite it, and link it. |

Researcher adds to this section every week, with a source, as a proposal. **A claim about the world with no
citation is an opinion, and opinions are written as opinions.**

## 6. Customer claims

| id | claim | status | note |
|---|---|---|---|
| CC-001 | Edo State Health Insurance Commission uses NeoInsure. | needs evidence | Already published on our own site, so the fact is public. Confirm the customer row, the products and the dates, then approve. |
| CC-002 | The quote from EDHIS's Head of IT, as published on plural.health. | needs evidence | The quote is public on our site. **Confirm the consent covers reuse on social media**, which is a different context from a website testimonial. Never trim a quote to make it stronger. |

Every other customer claim waits for a row in the customer table with naming consent, the right product, and a
date.

---

## 7. On our website today, and not to be repeated

These sentences are live on plural.health. The crew must not use them. Several of them should also come off the
site.

| what it says | why not |
|---|---|
| End to end encryption | In an EHR that runs dashboards and reports over the data, the server can read the data. That is not what end to end encryption means. A security researcher can take this apart in public in one post. Say AES-256 at rest and TLS in transit, if that is what is true. |
| Fully aligned with Nigeria's health data regulations | A compliance assertion, not a feature. Nobody is fully aligned with anything, and a regulator reads sentences like this differently from a buyer. Say what we do: encryption, role based access, access logs, backups, data held in ____. |
| Nigeria's most intelligent EHR | A superlative with no method behind it, and a comparative claim against competitors we do not name. Both are already forbidden. |
| Run your hospital more profitably | An outcome claim about someone else's revenue. Allowed only as a customer claim, with their number, their period, and their consent. |
| Grow enrolments. Boost renewals. Increase premiums. | Same. Three promises. |
| Seamless integration, scalable intelligent technology, easy to use solutions | Not a claims problem. A voice problem. See `voice.md`. |
| Bank grade encryption | Means nothing. Banks use AES-256 and so does everyone else. Name the cipher. |

---

## 8. What happens if this file stays empty

Guardian blocks every product claim and every naira figure. The crew ships observations, category education and
points of view, and says nothing about what Plural does.

That is the correct failure, and it is why this file is the first thing to fill.

**Start with PC-003, PC-060, PC-061 and PC-062.** They are the claims the company is actually built on, and
they are the four nobody has written down.
