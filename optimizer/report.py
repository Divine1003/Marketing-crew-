"""optimizer/report.py — the weekly proposal artifact.

Human-readable hypotheses with their citations, plus the objective score for the
week. Explicitly states nothing applies without approval. Emits proposals.md
(for the human) and proposals.json (for tooling / the apply step).
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from objective import Objective
from propose import Proposal


def build_report(proposals: list[Proposal], objective: Objective, *,
                 period_label: str, out_dir: str | Path) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    lines = [
        f"# Weekly optimizer proposals — {period_label}",
        "",
        f"**Objective** (engagement per unit approval effort): **{objective.score}**  ",
        f"engagement {objective.engagement:.0f} ÷ effort {objective.effort_units} "
        f"(avg approval {objective.avg_approval_seconds:.0f}s · kill {objective.kill_rate:.2f} · edit {objective.edit_rate:.2f})",
        "",
        "_Recommend-only: nothing below changes drafting until a human approves it. "
        "The optimizer cannot touch the no-go list, reply cap, or budget._",
        "",
    ]
    if not proposals:
        lines += ["No proposals this week — metrics on track and HITL health within bounds."]
    for p in proposals:
        lines += [
            f"## {p.id} · {p.lever} ({p.kind}) → {p.target_metric}",
            f"- **Hypothesis:** {p.hypothesis}",
            f"- **Targets:** {p.target_metric}" + (f" on {p.platform}" if p.platform else ""),
            f"- **Why (citation):** {p.evidence}",
            f"- **Expected:** {p.expected_direction}",
            f"- **Status:** {p.status} — awaiting human approval",
            "",
        ]

    md_path = out_dir / "proposals.md"
    json_path = out_dir / "proposals.json"
    md_path.write_text("\n".join(lines))
    json_path.write_text(json.dumps(
        {"period": period_label, "objective": asdict(objective),
         "proposals": [asdict(p) for p in proposals]}, indent=2))
    return {"md": str(md_path), "json": str(json_path), "count": len(proposals)}
