"""Interactive CLI for the skills demo.

Lets the user pick a suggested prompt, run all three at once, or type their
own — and shows a side-by-side token comparison plus both answers.

Run with:  uv run python -m src.cli
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from src.shared.prompts import PROMPTS
from src.with_skills import RunRecord as SkillsRecord, build_skills_runner
from src.without_skills import RunRecord as BaselineRecord, build_baseline_runner


@dataclass
class _Pair:
    label: str
    prompt: str
    baseline: BaselineRecord
    skills: SkillsRecord
    baseline_seconds: float
    skills_seconds: float


def _banner(console: Console) -> None:
    console.print(
        Panel.fit(
            "[bold]testing-skills[/bold] — DeepAgents skills demo\n"
            "Compare: [red]fat system prompt[/red]  vs  [green]progressive disclosure[/green]",
            border_style="cyan",
        )
    )


def _menu(console: Console) -> str:
    console.print("\n[bold]Suggested prompts:[/bold]")
    for i, (skill, prompt) in enumerate(PROMPTS, start=1):
        short = prompt if len(prompt) <= 80 else prompt[:77] + "..."
        console.print(f"  [cyan][{i}][/cyan] [yellow]{skill:16s}[/yellow] {short}")
    console.print(f"  [cyan][{len(PROMPTS) + 1}][/cyan] Run ALL and show totals")
    console.print(f"  [cyan][{len(PROMPTS) + 2}][/cyan] Enter your own prompt")
    console.print(f"  [cyan][q][/cyan] Quit")

    valid = [str(i) for i in range(1, len(PROMPTS) + 3)] + ["q", "Q"]
    return Prompt.ask("\nChoice", choices=valid, show_choices=False)


def _run_pair(
    label: str,
    prompt: str,
    run_baseline,
    run_skills,
    console: Console,
) -> _Pair:
    console.print(
        f"\n[dim]running prompt:[/dim] [italic]{prompt[:100]}{'...' if len(prompt) > 100 else ''}[/italic]"
    )

    console.print("[red]→ without_skills[/red] ...", end=" ")
    t0 = time.perf_counter()
    baseline = run_baseline(prompt, label)
    bt = time.perf_counter() - t0
    console.print(f"{bt:.1f}s, {baseline.total_tokens} tokens")

    console.print("[green]→ with_skills[/green] ...", end=" ")
    t0 = time.perf_counter()
    skills = run_skills(prompt, label)
    st = time.perf_counter() - t0
    console.print(f"{st:.1f}s, {skills.total_tokens} tokens")

    return _Pair(
        label=label,
        prompt=prompt,
        baseline=baseline,
        skills=skills,
        baseline_seconds=bt,
        skills_seconds=st,
    )


def _show_pair(pair: _Pair, console: Console) -> None:
    delta = pair.skills.total_tokens - pair.baseline.total_tokens
    pct = (delta / pair.baseline.total_tokens * 100) if pair.baseline.total_tokens else 0.0

    table = Table(title=f"Token comparison — {pair.label}", show_lines=True)
    table.add_column("metric", style="cyan")
    table.add_column("without_skills", justify="right", style="red")
    table.add_column("with_skills", justify="right", style="green")

    table.add_row("input_tokens", str(pair.baseline.input_tokens), str(pair.skills.input_tokens))
    table.add_row("output_tokens", str(pair.baseline.output_tokens), str(pair.skills.output_tokens))
    table.add_row(
        "total_tokens",
        f"[bold]{pair.baseline.total_tokens}[/bold]",
        f"[bold]{pair.skills.total_tokens}[/bold]",
    )
    table.add_row(
        "wall time",
        f"{pair.baseline_seconds:.2f}s",
        f"{pair.skills_seconds:.2f}s",
    )
    table.add_row("ai_messages (loop turns)", "1", str(pair.skills.ai_messages))

    console.print(table)
    sign = "saved" if delta < 0 else "spent"
    color = "green" if delta < 0 else "red"
    console.print(
        f"\n[bold]Δ tokens:[/bold] [{color}]{delta:+d} ({pct:+.1f}%)[/{color}]  "
        f"— skills [{color}]{sign}[/{color}] tokens vs baseline."
    )


def _show_answers(pair: _Pair, console: Console) -> None:
    console.print(
        Panel(
            Markdown(pair.baseline.answer or "_(empty)_"),
            title=f"[red]without_skills[/red] — {pair.label}",
            border_style="red",
        )
    )
    console.print(
        Panel(
            Markdown(pair.skills.answer or "_(empty)_"),
            title=f"[green]with_skills[/green] — {pair.label}",
            border_style="green",
        )
    )


def _show_totals(pairs: list[_Pair], console: Console) -> None:
    table = Table(title="Run totals (all prompts)", show_lines=True)
    table.add_column("prompt", style="cyan")
    table.add_column("without_skills total", justify="right", style="red")
    table.add_column("with_skills total", justify="right", style="green")
    table.add_column("Δ", justify="right", style="bold")

    sum_b = 0
    sum_s = 0
    for p in pairs:
        d = p.skills.total_tokens - p.baseline.total_tokens
        pct = (d / p.baseline.total_tokens * 100) if p.baseline.total_tokens else 0.0
        table.add_row(
            p.label,
            str(p.baseline.total_tokens),
            str(p.skills.total_tokens),
            f"{d:+d} ({pct:+.1f}%)",
        )
        sum_b += p.baseline.total_tokens
        sum_s += p.skills.total_tokens

    td = sum_s - sum_b
    tpct = (td / sum_b * 100) if sum_b else 0.0
    table.add_row(
        "[bold]TOTAL[/bold]",
        f"[bold]{sum_b}[/bold]",
        f"[bold]{sum_s}[/bold]",
        f"[bold]{td:+d} ({tpct:+.1f}%)[/bold]",
    )
    console.print(table)


def main() -> None:
    console = Console()
    _banner(console)

    console.print("\n[dim]Building both runners (this loads env and constructs the agent)...[/dim]")
    run_baseline = build_baseline_runner()
    run_skills = build_skills_runner()
    console.print("[dim]Ready.[/dim]")

    while True:
        choice = _menu(console)
        if choice.lower() == "q":
            console.print("\n[dim]bye[/dim]")
            return

        if choice == str(len(PROMPTS) + 1):
            pairs: list[_Pair] = []
            for skill, prompt in PROMPTS:
                pairs.append(_run_pair(skill, prompt, run_baseline, run_skills, console))
            console.print()
            _show_totals(pairs, console)

            if Prompt.ask("\nShow individual answers?", choices=["y", "n"], default="n") == "y":
                for p in pairs:
                    _show_answers(p, console)
        elif choice == str(len(PROMPTS) + 2):
            user_prompt = Prompt.ask("\n[bold]Your prompt[/bold]").strip()
            if not user_prompt:
                console.print("[red]empty prompt, skipping[/red]")
                continue
            pair = _run_pair("custom", user_prompt, run_baseline, run_skills, console)
            console.print()
            _show_pair(pair, console)
            if Prompt.ask("\nShow both answers?", choices=["y", "n"], default="y") == "y":
                _show_answers(pair, console)
        else:
            idx = int(choice) - 1
            skill, prompt = PROMPTS[idx]
            pair = _run_pair(skill, prompt, run_baseline, run_skills, console)
            console.print()
            _show_pair(pair, console)
            if Prompt.ask("\nShow both answers?", choices=["y", "n"], default="y") == "y":
                _show_answers(pair, console)

        if Prompt.ask("\nAnother run?", choices=["y", "n"], default="y") == "n":
            console.print("\n[dim]bye[/dim]")
            return


if __name__ == "__main__":
    main()
