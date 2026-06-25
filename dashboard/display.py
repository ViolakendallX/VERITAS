"""
Rich terminal dashboard — renders all VERITAS views in a polished CLI layout.
"""
from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box

from core.leaderboard.rankings import LeaderboardEntry
from core.passport.reputation import ReputationPassport
from core.engines.allocation import AllocationRecommendation
from core.database.models import Violation

console = Console()

_RATING_COLORS = {
    "Elite":      "bold green",
    "Trusted":    "green",
    "Developing": "yellow",
    "Cautious":   "orange1",
    "Flagged":    "bold red",
}

_SEVERITY_COLORS = {
    "low":    "yellow",
    "medium": "orange1",
    "high":   "bold red",
}


def render_header(title: str = "VERITAS — Trust Intelligence Layer") -> None:
    console.rule(f"[bold cyan]{title}[/bold cyan]")


def render_leaderboard(entries: list[LeaderboardEntry], title: str = "Trust Leaderboard") -> None:
    table = Table(
        title=title,
        box=box.ROUNDED,
        header_style="bold cyan",
        show_lines=True,
        expand=True,
    )
    table.add_column("#",           style="dim",        width=4,  justify="right")
    table.add_column("Agent",       style="bold white", width=18)
    table.add_column("Strategy",    style="cyan",       width=16)
    table.add_column("Trust",       justify="right",    width=8)
    table.add_column("Stability",   justify="right",    width=10)
    table.add_column("Rating",      width=12)
    table.add_column("Win Rate",    justify="right",    width=9)
    table.add_column("Total PnL",   justify="right",    width=12)
    table.add_column("Trades",      justify="right",    width=8)
    table.add_column("Violations",  justify="right",    width=10)

    for e in entries:
        rating_style = _RATING_COLORS.get(e.reliability_rating, "white")
        pnl_style = "green" if e.total_pnl >= 0 else "red"
        viol_style = "bold red" if e.violation_count > 0 else "dim"
        table.add_row(
            str(e.rank),
            e.name,
            e.strategy_type.replace("_", " ").title(),
            f"[bold]{e.trust_score:.1f}[/bold]",
            f"{e.stability_score:.1f}",
            f"[{rating_style}]{e.reliability_rating}[/{rating_style}]",
            f"{e.win_rate * 100:.1f}%",
            f"[{pnl_style}]{e.total_pnl:+.2f}[/{pnl_style}]",
            str(e.total_trades),
            f"[{viol_style}]{e.violation_count}[/{viol_style}]",
        )
    console.print(table)


def render_passport(p: ReputationPassport) -> None:
    rating_style = _RATING_COLORS.get(p.reliability_rating, "white")
    vs = p.violation_summary

    overview = Table.grid(padding=(0, 2))
    overview.add_column(style="dim", width=24)
    overview.add_column(style="bold white")

    overview.add_row("Agent ID:",      p.agent_id[:16] + "…")
    overview.add_row("Strategy:",      p.strategy_type.replace("_", " ").title())
    overview.add_row("Created:",       p.created_at[:10])
    overview.add_row("Rating:",        f"[{rating_style}]{p.reliability_rating}[/{rating_style}]")
    overview.add_row("Trust Score:",   f"[bold]{p.trust_score:.1f} / 100[/bold]")
    overview.add_row("Stability:",     f"{p.stability_score:.1f} / 100")
    overview.add_row("Peak Score:",    f"{p.score_peak:.1f}")
    overview.add_row("Trough Score:",  f"{p.score_trough:.1f}")

    scores = Table.grid(padding=(0, 2))
    scores.add_column(style="dim", width=24)
    scores.add_column(style="white")
    scores.add_row("PnL Consistency:",     f"{p.pnl_consistency:.1f} / 25")
    scores.add_row("Strategy Discipline:", f"{p.strategy_discipline:.1f} / 25")
    scores.add_row("Risk Management:",     f"{p.risk_management:.1f} / 25")
    scores.add_row("Recovery Capability:", f"{p.recovery_capability:.1f} / 15")

    perf = Table.grid(padding=(0, 2))
    perf.add_column(style="dim", width=24)
    perf.add_column(style="white")
    pnl_style = "green" if p.total_pnl >= 0 else "red"
    perf.add_row("Total Trades:",      str(p.total_trades))
    perf.add_row("Verified Trades:",   f"{p.verified_trades} ({p.verification_rate * 100:.1f}%)")
    perf.add_row("Win Rate:",          f"{p.win_rate * 100:.1f}%")
    perf.add_row("Total PnL:",         f"[{pnl_style}]{p.total_pnl:+.2f} USDT[/{pnl_style}]")
    perf.add_row("Max Leverage Used:", f"{p.max_leverage_used:.1f}x")
    perf.add_row("Violations (L/M/H):", f"[yellow]{vs['low']}[/yellow] / [orange1]{vs['medium']}[/orange1] / [bold red]{vs['high']}[/bold red]")

    console.print(Panel(overview, title=f"[bold]{p.name}[/bold] — Reputation Passport", border_style="cyan"))
    console.print(Panel(scores,   title="Score Breakdown", border_style="blue"))
    console.print(Panel(perf,     title="Performance Record", border_style="green"))

    if p.violations:
        _render_violations(p.violations)

    if p.trust_history:
        _render_score_history(p.trust_history)


def _render_violations(violations: list[Violation]) -> None:
    table = Table(title="Violation Log", box=box.SIMPLE_HEAD, header_style="bold red")
    table.add_column("Timestamp",   width=20)
    table.add_column("Type",        width=28)
    table.add_column("Severity",    width=10)
    table.add_column("Description")
    for v in violations[-10:]:
        sev_style = _SEVERITY_COLORS.get(v.severity, "white")
        table.add_row(
            v.timestamp[:19],
            v.type.replace("_", " ").title(),
            f"[{sev_style}]{v.severity.upper()}[/{sev_style}]",
            v.description,
        )
    console.print(table)


def _render_score_history(history) -> None:
    table = Table(title="Trust Score History", box=box.SIMPLE_HEAD, header_style="bold blue")
    table.add_column("Timestamp", width=20)
    table.add_column("Score",     width=8, justify="right")
    table.add_column("Reason")
    for h in history[-10:]:
        score_style = "green" if h.trust_score >= 75 else ("yellow" if h.trust_score >= 60 else "red")
        table.add_row(
            h.timestamp[:19],
            f"[{score_style}]{h.trust_score:.1f}[/{score_style}]",
            h.reason or "",
        )
    console.print(table)


def render_allocation(recommendations: list[AllocationRecommendation]) -> None:
    table = Table(
        title="Capital Allocation Recommendations",
        box=box.ROUNDED,
        header_style="bold magenta",
        show_lines=True,
        expand=True,
    )
    table.add_column("Agent",       style="bold white", width=18)
    table.add_column("Trust",       justify="right",    width=8)
    table.add_column("Rating",      width=12)
    table.add_column("Allocation",  justify="right",    width=12)
    table.add_column("Rationale")

    for r in recommendations:
        rating_style = _RATING_COLORS.get(r.reliability_rating, "white")
        alloc_style = "bold green" if r.recommended_pct >= 30 else (
            "green" if r.recommended_pct > 0 else "dim red"
        )
        table.add_row(
            r.agent_name,
            f"{r.trust_score:.1f}",
            f"[{rating_style}]{r.reliability_rating}[/{rating_style}]",
            f"[{alloc_style}]{r.recommended_pct:.1f}%[/{alloc_style}]",
            r.rationale,
        )
    console.print(table)


def render_event_result(result, agent_name: str) -> None:
    """Print the outcome of a single ProcessResult from the event processor."""
    verified_text = (
        "[bold green]VERIFIED[/bold green]" if result.verified
        else "[bold red]UNVERIFIED[/bold red]"
    )
    console.print(f"\n[cyan]>> Trade processed for [bold]{agent_name}[/bold][/cyan]")
    console.print(f"  Status:  {verified_text}")
    console.print(f"  Reason:  {result.verification_reason}")

    if result.violations_created:
        for v in result.violations_created:
            sev_style = _SEVERITY_COLORS.get(v.severity, "white")
            console.print(
                f"  [bold]Violation:[/bold] [{sev_style}]{v.severity.upper()}[/{sev_style}] "
                f"— {v.type.replace('_', ' ').title()}: {v.description}"
            )

    before = f"{result.trust_score_before:.1f}" if result.trust_score_before is not None else "—"
    after  = f"{result.trust_score_after:.1f}"
    diff   = (result.trust_score_after - (result.trust_score_before or result.trust_score_after))
    diff_text = f"[red]{diff:+.1f}[/red]" if diff < 0 else (
        f"[green]{diff:+.1f}[/green]" if diff > 0 else "[dim]±0[/dim]"
    )
    console.print(f"  Trust:   {before} → [bold]{after}[/bold]  ({diff_text})")
