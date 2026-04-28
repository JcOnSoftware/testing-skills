"""Run both approaches and print a side-by-side comparison.

Usage:
    uv run python -m src.compare
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.table import Table

from src.shared.instructions import build_inline_system_prompt
from src.shared.paths import RESULTS_DIR
from src.with_skills import run_with_skills
from src.without_skills import run_without_skills


def _save_run(payload: dict) -> Path:
    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS_DIR / f"run-{stamp}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    return path


def main() -> None:
    console = Console()

    console.rule("[bold]without_skills[/bold]  (fat system prompt every turn)")
    console.print(
        f"system_prompt size: [yellow]{len(build_inline_system_prompt())}[/yellow] chars"
    )
    without = run_without_skills()

    console.rule("[bold]with_skills[/bold]  (progressive disclosure)")
    with_records = run_with_skills()

    table = Table(title="Token comparison per prompt", show_lines=True)
    table.add_column("Skill targeted", style="cyan")
    table.add_column("without_skills total", justify="right", style="red")
    table.add_column("with_skills total", justify="right", style="green")
    table.add_column("delta (with - without)", justify="right", style="bold")

    sum_without = 0
    sum_with = 0
    for w, s in zip(without, with_records, strict=True):
        delta = s.total_tokens - w.total_tokens
        delta_pct = (delta / w.total_tokens * 100) if w.total_tokens else 0
        table.add_row(
            w.skill,
            f"{w.total_tokens}",
            f"{s.total_tokens}",
            f"{delta:+d} ({delta_pct:+.1f}%)",
        )
        sum_without += w.total_tokens
        sum_with += s.total_tokens

    total_delta = sum_with - sum_without
    total_pct = (total_delta / sum_without * 100) if sum_without else 0
    table.add_row(
        "[bold]TOTAL[/bold]",
        f"[bold]{sum_without}[/bold]",
        f"[bold]{sum_with}[/bold]",
        f"[bold]{total_delta:+d} ({total_pct:+.1f}%)[/bold]",
    )

    console.print(table)

    console.print(
        "\n[dim]Note: skills can use MORE tokens for short single-shot tasks "
        "because the agent loop adds tool-call overhead. Their advantage shows "
        "when capabilities scale (more skills) or when a single skill is reused "
        "many times in one session.[/dim]"
    )

    payload = {
        "without_skills": [vars(r) for r in without],
        "with_skills": [vars(r) for r in with_records],
        "totals": {
            "without_skills": sum_without,
            "with_skills": sum_with,
            "delta": total_delta,
            "delta_pct": total_pct,
        },
    }
    saved = _save_run(payload)
    console.print(f"\n[dim]Saved raw run data → {saved.relative_to(RESULTS_DIR.parent)}[/dim]")


if __name__ == "__main__":
    main()
