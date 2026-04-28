"""Run ONE prompt through the skills agent and print a full per-turn trace.

This is the "what is the agent actually doing?" tool. Use it when the token
numbers look suspiciously high — it shows you exactly how many turns the
loop took, every tool call, and whether files got re-read.

Usage:
    uv run python -m src.diagnose                  # default: report-writer prompt
    uv run python -m src.diagnose date-formatter   # named preset
    uv run python -m src.diagnose arxiv-search
    uv run python -m src.diagnose "your custom prompt here"
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.shared.bootstrap import load_env_or_exit, model_name
from src.shared.paths import PROJECT_ROOT, RESULTS_DIR, SKILLS_DIR
from src.shared.prompts import PROMPTS
from src.shared.tracing import TraceReport, build_trace
from src.with_skills import SHORT_SYSTEM_PROMPT


def _resolve_prompt(arg: str | None) -> tuple[str, str]:
    if not arg:
        for skill, prompt in PROMPTS:
            if skill == "report-writer":
                return skill, prompt
        return PROMPTS[0]
    for skill, prompt in PROMPTS:
        if skill == arg:
            return skill, prompt
    return "custom", arg


def _print_turns(report: TraceReport, console: Console) -> None:
    table = Table(title="Per-turn breakdown", show_lines=False)
    table.add_column("#", justify="right", style="dim")
    table.add_column("kind", style="cyan")
    table.add_column("in", justify="right", style="red")
    table.add_column("out", justify="right", style="green")
    table.add_column("cum_in", justify="right", style="dim red")
    table.add_column("tool calls / preview", overflow="fold")

    for t in report.turns:
        if t.tool_calls:
            preview = " ; ".join(
                f"{tc['name']}({_short_args(tc.get('args'))})" for tc in t.tool_calls
            )
        elif t.kind == "ToolMessage":
            preview = f"[dim]result[{t.content_length} chars][/dim] {t.content_preview}"
        else:
            preview = t.content_preview

        in_str = str(t.input_tokens) if t.input_tokens else ""
        out_str = str(t.output_tokens) if t.output_tokens else ""
        cum_str = str(t.cum_input) if t.input_tokens else ""

        table.add_row(str(t.index), t.kind, in_str, out_str, cum_str, preview)

    console.print(table)


def _short_args(args) -> str:
    if not args:
        return ""
    if isinstance(args, dict):
        bits = []
        for k, v in args.items():
            sv = str(v)
            if len(sv) > 60:
                sv = sv[:57] + "..."
            bits.append(f"{k}={sv}")
        return ", ".join(bits)
    return str(args)[:80]


def _print_summary(report: TraceReport, console: Console) -> None:
    summary = Table(title="Aggregate summary", show_header=False, box=None)
    summary.add_row("[bold]total tokens[/bold]", str(report.total_tokens))
    summary.add_row("input tokens", str(report.total_input))
    summary.add_row("output tokens", str(report.total_output))
    summary.add_row("AI turns (loop iterations)", str(report.ai_turns))
    summary.add_row("Tool result messages", str(report.tool_turns))
    console.print(summary)

    console.print("\n[bold]Tool-call frequency[/bold]")
    if report.tool_call_frequency:
        for name, count in report.tool_call_frequency.most_common():
            console.print(f"  {name}: [yellow]{count}[/yellow]")
    else:
        console.print("  [dim](no tool calls)[/dim]")

    console.print("\n[bold]Files / paths touched[/bold]")
    if report.files_read:
        for path, count in report.files_read.most_common():
            marker = " [red](repeated!)[/red]" if count > 1 else ""
            console.print(f"  {path}: [yellow]{count}[/yellow]{marker}")
    else:
        console.print("  [dim](none)[/dim]")

    console.print("\n[bold]Anomalies[/bold]")
    if report.redundant_reads:
        console.print(
            f"  [red]Redundant reads:[/red] {', '.join(report.redundant_reads)} "
            "(agent read the same file more than once — wasted tokens)"
        )
    if report.paths_outside_skills:
        console.print(
            f"  [red]Paths outside skills/:[/red] {', '.join(report.paths_outside_skills)} "
            "(agent explored files we did not expect)"
        )
    if not report.redundant_reads and not report.paths_outside_skills:
        console.print("  [green]none detected[/green]")


def main() -> None:
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    label, prompt = _resolve_prompt(arg)

    console = Console()
    console.print(
        Panel.fit(
            f"[bold]diagnose[/bold] — single-prompt trace\n"
            f"label: [yellow]{label}[/yellow]\n"
            f"prompt: [italic]{prompt}[/italic]",
            border_style="cyan",
        )
    )

    load_env_or_exit()
    agent = create_deep_agent(
        model=f"openai:{model_name()}",
        system_prompt=SHORT_SYSTEM_PROMPT,
        skills=[str(SKILLS_DIR)],
        backend=FilesystemBackend(root_dir=str(PROJECT_ROOT), virtual_mode=True),
    )

    console.print("[dim]invoking...[/dim]")
    result = agent.invoke({"messages": [("user", prompt)]})
    report = build_trace(result)

    console.print()
    _print_turns(report, console)
    console.print()
    _print_summary(report, console)

    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = RESULTS_DIR / f"trace-{label}-{stamp}.json"
    out.write_text(json.dumps(report.as_dict(), indent=2, ensure_ascii=False))
    console.print(f"\n[dim]Saved trace → {out.relative_to(RESULTS_DIR.parent)}[/dim]")


if __name__ == "__main__":
    main()
