#!/usr/bin/env python3
"""tests/run_all.py — run every offline suite (Streams B, C, D) and total up.

No network, no DB. This is the project's offline acceptance gate.
"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

SUITES = ["run_offline", "test_scanner", "test_pipeline", "test_surfaces",
          "test_dashboard", "test_lanes", "test_optimizer", "test_pilot"]  # B,C,D,E,G,F,H,pilot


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
