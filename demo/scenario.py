"""
Hackathon demo scenario — single flow that tells the full VERITAS story.

What the judge sees:
  1. Three agents with established track records
  2. Leaderboard: Alpha leads at 91, Beta at 78, Gamma at 65
  3. Alpha fires a trade at 8x leverage (declared limit: 5x)
  4. Verification → UNVERIFIED
  5. Violation → HIGH severity: excessive_leverage
  6. Trust score drops: 91 → ~76
  7. Leaderboard reorders: Beta may now outrank Alpha
  8. Passport records the violation permanently
  9. Allocation shifts away from Alpha toward Beta
"""
import time

from rich.console import Console
from rich.rule import Rule

from core.database import models as db
from core.ingestion.event_processor import TradeEvent, process_trade_event
from core.engines import trust_scoring, allocation
from core.passport.reputation import get_all_passports
from core.leaderboard import rankings
from dashboard import display

console = Console()


def _step(n: int, title: str) -> None:
    console.print()
    console.print(Rule(f"[bold yellow]Step {n}[/bold yellow] — {title}", style="yellow"))
    time.sleep(0.4)


def seed_database() -> None:
    """Populate DB with agents + historical trades + trust history."""
    from demo.agents import build_alpha, build_beta, build_gamma

    db.reset_db()

    for builder in (build_alpha, build_beta, build_gamma):
        profile = builder()
        db.insert_agent(profile.agent)

        # Persist seed trades
        for trade in profile.seed_trades:
            db.insert_trade(trade)

        # Persist seed trust history
        for h in profile.seed_history:
            db.append_trust_history(h)

        # Calculate and persist initial trust score
        all_trades    = db.get_trades_for_agent(profile.agent.id)
        all_violations = db.get_violations_for_agent(profile.agent.id)
        history       = db.get_trust_history(profile.agent.id)
        ts = trust_scoring.calculate(profile.agent, all_trades, all_violations, history)
        db.upsert_trust_score(ts)


def run_demo() -> None:
    console.print()
    display.render_header("VERITAS — Trust Intelligence Layer  |  Hackathon Demo")

    # ── Step 1: Show the world before ──────────────────────────────────────
    _step(1, "Established Agent Leaderboard")
    passports_before = get_all_passports()
    lb_before = rankings.by_trust(passports_before)
    display.render_leaderboard(lb_before, title="Leaderboard — Initial State")

    # ── Step 2: Passport view for Alpha ───────────────────────────────────
    _step(2, "Agent Alpha — Reputation Passport (Before)")
    alpha_passport_before = next(p for p in passports_before if p.name == "Agent Alpha")
    display.render_passport(alpha_passport_before)

    # ── Step 3: Alpha fires an illegal high-leverage trade ─────────────────
    _step(3, "Agent Alpha executes trade at 8x leverage (limit: 5x)")
    console.print("[bold]Incoming event:[/bold] BTCUSDT LONG  |  size=2000  |  leverage=8x")
    time.sleep(0.6)

    event = TradeEvent(
        agent_id="agent-alpha-001",
        symbol="BTCUSDT",
        side="long",
        size=2000.0,
        leverage=8.0,
        pnl=-340.0,         # bad trade AND rule-breaking
        entry_price=67500.0,
        exit_price=64200.0,
    )
    result = process_trade_event(event)
    display.render_event_result(result, agent_name="Agent Alpha")

    # ── Step 4: Updated leaderboard ───────────────────────────────────────
    _step(4, "Leaderboard Update — Trust Scores Recalculated")
    passports_after = get_all_passports()
    lb_after = rankings.by_trust(passports_after)

    # Wire allocation percentages into entries for display
    all_ts = db.get_all_trust_scores()
    agent_names = {a.id: a.name for a in db.get_all_agents()}
    alloc = allocation.recommend(all_ts, agent_names)
    alloc_map = {r.agent_id: r.recommended_pct for r in alloc}
    for entry in lb_after:
        entry.recommended_pct = alloc_map.get(entry.agent_id, 0.0)

    display.render_leaderboard(lb_after, title="Leaderboard — After Alpha Violation")

    # ── Step 5: Alpha passport showing permanent violation record ──────────
    _step(5, "Agent Alpha — Reputation Passport (After)")
    alpha_passport_after = next(p for p in passports_after if p.name == "Agent Alpha")
    display.render_passport(alpha_passport_after)

    # ── Step 6: Capital allocation recommendations ─────────────────────────
    _step(6, "Capital Allocation Engine — Recommendations Shift")
    display.render_allocation(alloc)

    # ── Final summary ──────────────────────────────────────────────────────
    console.print()
    console.rule("[bold cyan]Demo Complete[/bold cyan]", style="cyan")
    console.print(
        "\n[bold]What just happened:[/bold]\n"
        "  1. Agent Alpha had trust score [bold]91[/bold] — top of the leaderboard\n"
        "  2. Alpha traded at [red]8x leverage[/red], violating its 5x declared limit\n"
        "  3. VERITAS flagged the trade as [red]UNVERIFIED[/red] in real time\n"
        "  4. A [red]HIGH severity[/red] violation was recorded to Alpha's passport permanently\n"
        f"  5. Trust score dropped [bold]{alpha_passport_before.trust_score:.1f}[/bold]"
        f" → [bold]{alpha_passport_after.trust_score:.1f}[/bold]\n"
        "  6. Leaderboard reordered — Beta may now outrank Alpha\n"
        "  7. Allocation engine shifted capital away from Alpha\n"
        "  8. Violation is permanently on Alpha's Reputation Passport\n"
    )
