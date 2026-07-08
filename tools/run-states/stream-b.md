# Run-state — Stream B (crew runtime & model gateway)

> Externalized run-state. Append-only; must survive a context reset.
> Calibrated honesty: record what is actually done vs pending, never "as-completed."

## Status: BUILT & OFFLINE-VALIDATED — live run PENDING (needs gateway + Stream A DB)

The runtime, model seam, and ledger helpers exist and pass a 24-check offline
suite using mocks. Nothing has been run against a live LiteLLM gateway, a real
Claude endpoint, or a real database.

## Deliverables — state
- [x] `crew/config.py` — role→alias mapping + per-alias capability registry; the
      "model is config" surface. Swapping a model = gateway-config + one registry row.
- [x] `crew/model.py` — Anthropic Messages client that ALWAYS posts to the gateway
      `/v1/messages`; capability flags (prompt caching, extended thinking) clamped
      to per-alias capabilities; pluggable transport (`UrllibTransport` real,
      `MockTransport` offline). No SDK import at module load (Agent SDK is a
      drop-in later; crew logic stays in our layer).
- [x] `crew/agent.py` — Tool/Agent abstractions + the model→tool_use→dispatch→
      tool_result loop with max_turns and tool-error containment.
- [x] `crew/ledger.py` — read/write helpers: canon (incl. pgvector semantic
      search), targets, full content_item lifecycle each writing a content_event,
      scan/media/snapshot writers, reply-cap query, HITL-health reads. Connection
      is injected (decoupled, testable).
- [x] `gateway/litellm-config.yaml` — seam stubbed in Stream A; aliases point at
      Claude for v1.
- [x] `tests/run_offline.py` — 24 checks, all passing.

## Verified OFFLINE (mocks; no network, no DB)
- [x] All Python compiles.
- [x] model: routes to `{ANTHROPIC_BASE_URL}/v1/messages`, sends anthropic-version,
      resolves alias from role.
- [x] capability flags: caching sets cache_control on Claude aliases, OFF for
      non-Claude aliases (graceful degrade) and when the flag is off; extended
      thinking gated by alias support. **Acceptance "flags toggle caching" met.**
- [x] model swap: identical call code runs under a Claude alias and a non-Claude
      alias with no code change. **Acceptance "model swap = config" met (offline).**
- [x] agent: tool dispatched, tool_result fed back, loop ends on text; unknown
      tool returns is_error without crashing the loop.
- [x] ledger: create_item + 'drafted' event; submit sets awaiting_review_at;
      review computes approval_seconds from awaiting_review_at and logs the right
      event; kill carries reason; reply cap boundary.

## PENDING — live acceptance (needs the gateway running + Stream A applied)
- [ ] Start LiteLLM: `litellm --config gateway/litellm-config.yaml --port 4000`;
      `export ANTHROPIC_BASE_URL=http://localhost:4000`.
- [ ] Real agent call routes through LiteLLM — **verify in proxy logs** (the
      acceptance criterion that needs a live proxy; offline proves the request
      shape, not the proxy hop).
- [ ] Repoint an alias to a non-Claude model in the gateway config and re-run the
      same agent — confirm it works end-to-end (offline proves the call path; this
      proves a real second provider).
- [ ] `Ledger.connect()` against the Stream-A database; round-trip an item through
      drafted→awaiting_review→approved and confirm content_event rows + a non-null
      approval_seconds.
- [ ] `search_canon()` returns sensible neighbours with real (gateway) embeddings.

## Notes / decisions
- Transport via stdlib urllib so the runtime has no hard third-party dep at import;
  `requests`/`anthropic` SDK are drop-in if preferred.
- Capability registry defaults unknown aliases to a conservative 'other' profile,
  so a typo or new model never silently assumes Claude-only features.

## Next
- Stream C (scanning & scoring) and Stream D (content pipeline) both depend on A+B
  and can run in parallel. C uses agent.py (scan/score agents) + ledger.log_scan +
  the no-go screen reading `no_go` canon; D uses the draft role + ledger.create_item.
