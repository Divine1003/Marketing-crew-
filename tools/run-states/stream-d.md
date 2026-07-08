# Run-state — Stream D (content pipeline)

> Append-only; must survive a context reset. Calibrated honesty: done vs pending.

## Status: BUILT & OFFLINE-VALIDATED — live run PENDING (needs A's DB + real image-gen)

Caption + media + pack assembly exist and pass a 17-check offline suite (Pillow
present, so media dimensions are verified on real files). Model calls are mocked;
real image generation is a stub.

## Deliverables — state
- [x] `pipeline/specs.yaml` — per-platform caption limits, link placement, and exact
      media dimensions; `media.name` → content_media.platform_spec.
- [x] `pipeline/caption.py` — per-platform final captions via the draft model role;
      enforces char limit and the link rule (X/LinkedIn/IG: no body link → placement
      set; Facebook: body link kept).
- [x] `pipeline/media.py` — spec lookup, exact-dimension placeholder generation,
      cover-resize+center-crop, and dimension validation (Pillow). Video deferred.
- [x] `pipeline/pack.py` — weekly pack assembler: captions + sized media + ledger
      writes (`add_media`, `set_draft`) + staging index (CSV+JSON) in scheduling order.
- [x] `crew/ledger.py` — added `set_draft()` so the pipeline writes caption/link onto
      a content_item (stays 'drafted').

## Verified OFFLINE (mock model + Pillow)
- [x] caption: X trimmed to ≤280; LinkedIn/X strip body links (placement
      first_comment); Instagram → bio; Facebook keeps body link. **Acceptance: link
      placement set per platform.**
- [x] media: default specs resolve; generated + resized assets match spec dims
      exactly; validation catches mismatch. **Acceptance: media match platform specs.**
- [x] pack: index 1:1 with requests, ordered by scheduled_for; per-platform link
      placement; content_media written with platform_spec; caption written back;
      on-disk media validates against spec; index files emitted. **Acceptance:
      pack index 1:1 with content_items.**

## PENDING — live
- [ ] Real image generation: implement the generator hook (image API / GPU-burst
      tier) behind `media.ensure_media` — placeholder swaps out, dimensions stay enforced.
- [ ] Real draft model: run captions through the live gateway (Stream B) with the
      seeded brand-voice canon, not a mock.
- [ ] Run against A's DB: confirm content_media rows + content_item caption/link
      updates persist; pack index matches content_item rows 1:1 in the DB.
- [ ] Video assembly from Drive footage — deferred (OpenCV/FFmpeg microservice).

## Notes
- Caption limits in specs.yaml are current-ish defaults; verify per account.
- The staging index (CSV/JSON) is the Floor-1 human source of truth; Stream E turns
  it into the review→native-composer runbook surface.

## Next
- Stream E (Floor-1 publishing loop) consumes the pack index; Stream F adds the
  reactive fast lane that fast-tracks surfaced trend/reply items into this pipeline.
