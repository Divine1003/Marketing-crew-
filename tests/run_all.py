#!/usr/bin/env python3
"""tests/run_all.py — run every offline suite (Streams B, C, D) and total up.

No network, no DB. This is the project's offline acceptance gate.
"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

SUITES = ["run_offline", "test_scanner", "test_pipeline", "test_surfaces", "test_dashboard",
          "test_lanes", "test_optimizer",
          "test_stream_a", "test_stream_b", "test_stream_c", "test_stream_d", "test_stream_e",
          "test_stream_f", "test_stream_g", "test_stream_h", "test_stream_i", "test_stream_j",
          "test_stream_k", "test_stream_l"]
# test_pilot removed: the pilot/ folder was retired (see tools/run-states/x0.md).
# test_stream_a..l: schema (A), gateway+gates (B), console (C), Scout (D), Researcher (E), Editor (F),
#                   Guardian (G), Art Director (H), screens (I), Responder (J), analytics (K), Analyst (L).


def main() -> int:
    failed_total = 0
    for name in SUITES:
        mod = importlib.import_module(name)
        print("=" * 60)
        rc = mod.main()
        failed_total += rc
        print()
    print("=" * 60)
    print("ALL OFFLINE SUITES PASSED" if failed_total == 0
          else f"{failed_total} SUITE(S) HAD FAILURES")
    return 1 if failed_total else 0


if __name__ == "__main__":
    raise SystemExit(main())
