"""
VERITAS — Trust Intelligence Layer
Entry point.

Usage:
  python main.py demo        # Run the hackathon demo scenario
  python main.py leaderboard # Print current leaderboard
  python main.py passport <agent_id>  # Print a single agent passport
"""
import sys

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from core.database.models import init_db


def cmd_demo() -> None:
    from demo.scenario import seed_database, run_demo
    seed_database()
    run_demo()


def cmd_leaderboard() -> None:
    init_db()
    from core.leaderboard.rankings import by_trust
    from dashboard.display import render_header, render_leaderboard
    render_header()
    render_leaderboard(by_trust())


def cmd_passport(agent_id: str) -> None:
    init_db()
    from core.passport.reputation import get_passport
    from dashboard.display import render_header, render_passport
    p = get_passport(agent_id)
    if p is None:
        print(f"Agent not found: {agent_id}")
        sys.exit(1)
    render_header()
    render_passport(p)


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] == "demo":
        cmd_demo()
    elif args[0] == "leaderboard":
        cmd_leaderboard()
    elif args[0] == "passport" and len(args) >= 2:
        cmd_passport(args[1])
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
