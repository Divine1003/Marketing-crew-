# look.md: how Plural looks

Canon. Editor writes the image spec. The pipeline renders it. Guardian checks the result.

`voice.md` governs the words. This governs the pictures. Together they are the card, and the card is what
gets judged.

---

## 1. Where a picture can come from

Three places, in this order.

**Drive, cleared.** A real photograph we own, sitting in a folder marked cleared. Always the first choice.
A real counter in a real pharmacy beats anything we could generate.

**Generated.** Made to a spec Editor wrote. Used when no real photograph exists, or when the idea is a
diagram rather than a scene.

**Typography.** A sentence, set well, on a plain field. This is a legitimate image and often the strongest
one. A carousel of well set sentences is not a failure to find a picture.

**Never stock.** No smiling doctor with folded arms. No stethoscope on a laptop. No hands cupping a globe.
No lone figure looking hopefully at a sunrise. These pictures say nothing and everyone has seen them.

---

## 2. What we never show

These are not style preferences. Two of them are legal.

- **A real patient.** No identifiable person receiving care, no face, no hospital wristband, no bed.
- **Anything shot in a clinical setting where a person appears**, unless a release is on file. Footage from
  a clinic starts with no release. A vision check can suggest a person is visible. Only a human clears it.
- **A clinical procedure.** No needles entering skin, no wounds, no surgery, no blood.
- **Drug packaging, a pill, a blister pack, or a branded medicine.** We sell software.
- **A screen holding patient data**, even invented data that looks real. If a screenshot is needed, the
  screen shows a schedule, a stock count, a claim, never a diagnosis or a name.
- **A named competitor's product, logo, or interface.**
- **A customer's premises, staff, or logo**, unless the consent table says we may.
- **A person we cannot identify the rights to.** If you cannot say where the face came from, it does not ship.

---

## 3. What we do show

The work, not the feeling about the work.

A dispensing counter. A shelf with a gap in it. A register. A queue. A form filled in by hand. A phone held
sideways at a front desk. A screen showing a stock count. Hands. Paper. The unglamorous middle of a working
day, in a room a Nigerian pharmacist or hospital administrator would recognise as theirs.

**The recognition test applies to pictures exactly as it does to sentences.** Could someone who works in that
room look at this and think *that is my Tuesday*? If the room could be anywhere, it is stock, whoever made it.

---

## 4. Text inside a picture

**A model never renders text.** Not a word, not a number, not a licence code.

The pipeline generates the artwork, and composites the words on top from fields Editor supplied. Generated
text misspells Nigerian names, mangles naira figures, and invents licence numbers. Every one of those costs a
reviewer's attention on a mistake that should have been impossible.

Composited text rules:
- Inter, the same faces as everything else.
- Minimum 4.5 to 1 contrast against whatever sits behind it. Check it, do not eyeball it.
- Never smaller than 28px on a 1080px canvas. It is read on a phone, in daylight, on the bus.
- Left aligned. Sentence case. No drop shadows, no outlines, no gradient fills.
- Naira figures use the ₦ sign and thousands separators. Every figure comes from an approved claim.

---

## 5. Colour and the mark

**Green means yes.** In the interface it means approved. In an image it means the thing being pointed at.
It never fills a background and it never decorates.

**Navy is the ground.** Type, fields, structure.

Backgrounds are quiet. A photograph, or a flat field, or a very slight tint. No gradients, no glows, no
mesh, no confetti, no arcs of light. The subject carries the image.

The Plural mark appears once, small, in one corner, and never over a face or the point of the picture. It is
not a watermark. If the mark has to be large for the image to feel like ours, the image is not ours.

---

## 6. Carousels

- **One idea per slide.** If a slide needs two sentences to state its idea, it is two slides.
- **Slide one is a promise.** What the reader gets if they swipe. Not a title.
- **The last slide is the action**, or it is the payoff. Never a logo on its own.
- **Every slide must regenerate on its own**, without touching the others. No slide may depend on the exact
  composition of the slide before it.
- Four to seven slides. Beyond seven, nobody arrives.

---

## 7. Alt text is part of the deliverable

Art Director writes it, because only the agent that made or chose the picture knows what is in it. Editor
checks it against the caption.

Describe what is in the picture and why it is there, in one sentence, for someone who cannot see it. If the
image carries text, the alt text carries the same text. A carousel needs alt text on every slide.

An image without alt text is an unfinished image, and the pack is not ready.

---

## 8. Sizes

Render to the exact canvas. Nothing is resized after the fact, because resizing is how text stops meeting
the contrast and size rules above.

| Where | Canvas |
|---|---|
| Instagram feed, portrait | 1080 × 1350 |
| Instagram carousel | 1080 × 1350, every slide the same |
| Instagram story and reel cover | 1080 × 1920 |
| LinkedIn single image | 1200 × 1200 |
| LinkedIn document carousel | 1080 × 1350 |
| X single image | 1600 × 900 |
| Facebook feed | 1200 × 630 |

Confirm these against the platform before a build. They move.

---

## 9. Audience changes the picture, not only the words

**`trade`**: plain, dry, exact. A screen, a form, a shelf. Wit is allowed and lands here, and it lands
through the fact, never through a cartoon.

**`public`**: warm, human, legible at a glance. Big type, few words, no jargon in the picture either. A
worried parent should not have to decode a diagram.

---

## 10. The last check

Cover the caption. Does the picture still say something true?

If it only works with the words attached, it is decoration, and decoration is what everyone else posts.
