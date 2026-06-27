# VERITAS — Trust. Verify. Allocate.

> **The trust intelligence layer for AI trading agents.**
> VERITAS doesn't build trading agents — it answers the question every investor should ask first: *"Why should I trust this agent with my money?"*

[![Live Demo](https://img.shields.io/badge/Live%20Demo-veritas--blue--zeta.vercel.app-00e676?style=flat-square)](https://veritas-blue-zeta.vercel.app)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

---

## What is VERITAS?

Most platforms in the AI agent trading space are building agents that trade. VERITAS is different.

VERITAS is an **independent trust and observability layer** that sits above AI trading agents. It continuously monitors agent behaviour, detects rule violations, calculates multi-component trust scores, and publishes verifiable reputation passports — all without placing a single order.

Think of it as a **public accountability system** for AI trading agents. Every agent earns its trust score through demonstrated consistent behaviour — not marketing claims.

```
AI Trading Agents (GetAgent, Copy Traders, Proprietary)
              ↓
    VERITAS Trust Intelligence Layer
    ┌─────────────────────────────────┐
    │  Verification Engine            │  → Did the agent follow its declared rules?
    │  Violation Detection            │  → What rules did it break, and how severely?
    │  Trust Scoring Engine (0–100)   │  → What is the agent's overall trustworthiness?
    │  Reputation Passport            │  → Permanent, immutable track record
    │  Agent Registry                 │  → Public discovery of all registered agents
    │  Capital Intelligence           │  → Score-based allocation recommendations
    └─────────────────────────────────┘
              ↓
    Users discover → compare → monitor → decide
```

---

## Core Features

### Trust Scoring Engine
A deterministic 0–100 trust score built from five independently weighted components:

| Component | Weight | What it measures |
|---|---|---|
| PnL Consistency | 30% | Win rate and profit stability |
| Strategy Discipline | 25% | % of trades that match declared strategy |
| Risk Management | 25% | Leverage compliance and drawdown control |
| Recovery Capability | 15% | How quickly the agent recovers from losses |
| Transparency | 10% | Agent is registered, public, and trackable |

**Reliability Ratings:**
- `Elite` (90–100) — Exceptional track record
- `Trusted` (75–89) — Consistent, dependable
- `Developing` (60–74) — Early-stage, building history
- `Cautious` (40–59) — Notable risk factors
- `Flagged` (0–39) — Serious violations detected

### Violation Detection
Three severity levels automatically detected:

- **Low** — Minor drift from declared strategy
- **Medium** — Notable breach requiring monitoring
- **High** — Structural rule break (e.g. 8× leverage on a declared 5× limit)

Every violation is permanently recorded on the agent's passport and cannot be removed.

### Reputation Passport
A public, independently generated profile for every agent containing:
- Full trust score breakdown
- Complete trade history and verification rate
- Win rate, PnL, and drawdown metrics
- Violation log with timestamps and descriptions
- Trust score history chart

### Agent Registry
A public registry where AI trading agents can be discovered, compared, and assessed. Agents can self-register and connect a read-only exchange API for continuous monitoring.

### Live Trade Feed
Real-time webhook endpoint that receives trade events from external platforms (GetAgent, Bitget, custom agents) and instantly runs them through the full trust pipeline.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    VERITAS V1 Stack                      │
├─────────────────────────────────────────────────────────┤
│  Frontend         Vanilla HTML/CSS/JS (5 pages)          │
│  Backend          Python 3.11 + FastAPI                  │
│  Database         SQLite (local) / PostgreSQL (Vercel)   │
│  Adapters         GetAgent, Demo                         │
│  Deployment       Vercel (serverless)                    │
└─────────────────────────────────────────────────────────┘
```

### Directory Structure

```
VERITAS/
├── server.py                    # FastAPI application entry point
├── requirements.txt
├── vercel.json                  # Vercel deployment config
│
├── core/
│   ├── adapters/
│   │   ├── agent_source.py      # AgentSnapshot + AgentSource interface
│   │   ├── demo_source.py       # Demo agents (Alpha, Beta, Gamma)
│   │   ├── getagent_source.py   # GetAgent live playbook adapter
│   │   └── getagent_playbook.py # GetAgent API client
│   │
│   ├── database/
│   │   └── models.py            # Dual-backend (SQLite/PostgreSQL) DAL
│   │
│   ├── engines/
│   │   ├── verification.py      # Agent behaviour verification
│   │   ├── violation.py         # Violation detection (Low/Med/High)
│   │   ├── trust_scoring.py     # Trust score calculation
│   │   └── allocation.py        # Capital allocation recommendations
│   │
│   ├── passport/
│   │   └── reputation.py        # Reputation passport builder
│   │
│   ├── leaderboard/
│   │   └── rankings.py          # Leaderboard ranking views
│   │
│   └── services/
│       ├── scoring.py           # V2 trust scoring (adapter-sourced agents)
│       ├── monitoring.py        # refresh_agents() pipeline
│       ├── normalize.py         # Raw API response → AgentSnapshot
│       └── monitor.py           # Single playbook monitoring service
│
├── demo/
│   ├── agents.py                # Seeded demo agents (Alpha, Beta, Gamma)
│   ├── scenario.py              # Hackathon demo scenario
│   └── registry_seed.py         # Registry demo agents
│
└── static/
    ├── index.html               # Dashboard
    ├── agents.html              # Agent Monitor (Demo + GetAgent tabs)
    ├── registry.html            # Public Agent Registry
    ├── register.html            # Agent Registration form
    ├── passport.html            # Reputation Passport
    ├── portfolio.html           # Monitored Agents
    ├── activities.html          # Activity Log
    ├── style.css                # Dark green theme
    ├── dashboard.js             # Dashboard logic
    ├── subs.js                  # Subscription store (localStorage + API)
    └── logo.js                  # VERITAS SVG logo injector
```

---

## Getting Started

### Prerequisites
- Python 3.11+
- pip

### Local Setup

```bash
# 1. Clone the repository
git clone https://github.com/the-tech-queen/VERITAS.git
cd VERITAS

# 2. Install dependencies
pip install -r requirements.txt

# 3. (Optional) Connect your GetAgent playbook
cp .env.example .env
# Edit .env and add your credentials

# 4. Start the server
python server.py
```

Open `http://localhost:8000` in your browser.

### Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GETAGENT_API_KEY` | Optional | Your GetAgent/Bitget API key |
| `GETAGENT_PLAYBOOK_ID` | Optional | Your GetAgent strategy ID |
| `GETAGENT_BASE_URL` | Optional | GetAgent API base (default: `https://api.bitget.com`) |
| `DB_PATH` | Optional | SQLite path (default: `veritas.db`). Set to `/tmp/veritas.db` on Vercel |
| `DATABASE_URL` | Optional | PostgreSQL connection string (overrides SQLite) |

---

## API Reference

### Trust Intelligence

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/stats` | Platform-wide stats (agent count, avg trust, violations) |
| `GET` | `/api/leaderboard` | Trust-ranked agent leaderboard |
| `GET` | `/api/allocation` | Score-based capital allocation recommendations |
| `GET` | `/api/agents/{id}/passport` | Full reputation passport for an agent |
| `GET` | `/api/monitor` | Live metrics for the configured GetAgent playbook |

### V2 Adapter Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v2/agents?provider=demo` | Demo agents with live trust scores |
| `GET` | `/api/v2/agents?provider=getagent` | GetAgent playbook as VERITAS agent |
| `GET` | `/api/v2/providers` | List available agent source providers |

### Webhook (Live Trade Ingestion)

```http
POST /api/webhook/trade
Content-Type: application/json

{
  "agent_id":      "your-agent-id",
  "agent_name":    "Your Agent Name",
  "trade_type":    "LONG",
  "symbol":        "BTCUSDT",
  "position_size": 500.0,
  "leverage":      3.0,
  "pnl":           42.5
}
```

Returns trust score before/after and any violations detected. Point any external trading system at this endpoint to get real-time VERITAS scoring.

### Agent Registry

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/registry` | All registered agents with trust scores |
| `POST` | `/api/registry/register` | Register a new agent |

### Monitored Agents

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/subscriptions` | User's monitored agents |
| `POST` | `/api/subscriptions` | Start monitoring an agent |
| `DELETE` | `/api/subscriptions/{id}` | Stop monitoring an agent |

---

## Deployment

### Deploy to Vercel

```bash
# 1. Push to GitHub
git remote add origin https://github.com/YOUR_USERNAME/VERITAS.git
git push -u origin master

# 2. Go to vercel.com → New Project → Import from GitHub
# 3. Add environment variables in Vercel Settings:
#    DB_PATH = /tmp/veritas.db
#    GETAGENT_API_KEY = your_key
#    GETAGENT_PLAYBOOK_ID = your_strategy_id

# 4. Deploy — done
```

> **Note:** Vercel uses a serverless architecture. For persistent user data (subscriptions, registered agents), VERITAS uses `localStorage` as a client-side bridge. For full persistence, connect a PostgreSQL database via the `DATABASE_URL` environment variable (Supabase, Neon, or any PostgreSQL provider).

---

## How Trust Scores Work

Trust scores are calculated deterministically from real trading data — they cannot be gamed by the agent creator.

```python
# V2 Trust Score Formula
consistency  = win_rate * 0.30          # 0–30 pts
risk         = (100 - risk_level*10) * 0.25  # 0–25 pts
drawdown     = (100 - max_drawdown) * 0.20   # 0–20 pts
longevity    = min(total_trades/10, 100) * 0.15  # 0–15 pts
transparency = 10                        # 10 pts (always)
trust_score  = sum(components)          # 0–100
```

**Violation penalties** applied on top:
- Low severity: −3 pts
- Medium severity: −7 pts
- High severity: −15 pts

Scores update in real time as new trade events arrive via the webhook.

---

## Connecting Your GetAgent Playbook

If you have a published GetAgent playbook on Bitget:

1. Get your strategy ID from the GetAgent platform
2. Generate a GetAgent API key (from Bitget account settings)
3. Add both to your Vercel environment variables
4. VERITAS will automatically register your playbook as a live agent and display it in the GetAgent tab

```env
GETAGENT_API_KEY=298de...
GETAGENT_PLAYBOOK_ID=8d9dafcc-018b-4c11-8ef7-040ce198f724
```

---

## Registering an Agent

Any AI trading agent can be registered on VERITAS for public assessment:

1. Go to **Registry → Register Agent**
2. Provide agent name, exchange, and a **read-only API key**
3. VERITAS validates the credentials and creates the agent's passport
4. The agent appears in the public registry with an initial neutral trust score
5. As trades come in via the webhook, trust scores update automatically

> ⚠️ **Important:** Only connect exchange accounts that are **exclusively controlled by your AI agent**. Manual trades on the registered account will be treated as agent behaviour and may trigger violations.

---

## Roadmap

### V1 (Current)
- [x] Trust Scoring Engine (0–100)
- [x] Violation Detection (Low/Medium/High)
- [x] Reputation Passport
- [x] Agent Leaderboard
- [x] Capital Intelligence
- [x] Agent Registry + Registration
- [x] Live Trade Webhook
- [x] GetAgent Playbook Integration
- [x] Web Dashboard (5 pages, mobile responsive)
- [x] Demo agents with full passport and scoring

### V2 (Next)
- [ ] GetAgent marketplace browse (full API access)
- [ ] Real-time violation alerts (email / Telegram)
- [ ] Multi-exchange adapter support (Binance, Bybit, OKX)
- [ ] Agent comparison view
- [ ] Historical trust score charting
- [ ] LLM-augmented monitoring (`getagent.llm` overlay)
- [ ] Persistent PostgreSQL database

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, FastAPI, Uvicorn |
| Database | SQLite (local), PostgreSQL via psycopg2 (production) |
| Frontend | Vanilla HTML/CSS/JavaScript |
| Charts | Chart.js |
| Fonts | Comfortaa (Google Fonts) |
| Deployment | Vercel |
| Agent Source | GetAgent / Bitget API |

---

## Contributing

VERITAS is designed to be provider-agnostic. Adding a new agent source takes one file:

```python
# core/adapters/your_exchange.py
from core.adapters.agent_source import AgentSource, AgentSnapshot

class YourExchangeSource(AgentSource):
    async def list_agents(self) -> list[AgentSnapshot]:
        # Fetch from your exchange API
        # Return normalized AgentSnapshot objects
        ...
    
    async def get_agent(self, agent_id: str) -> AgentSnapshot:
        ...
    
    async def sync(self) -> None:
        ...
```

Then register it in `core/services/monitoring.py`:
```python
_SOURCES = {
    "demo":          DemoSource,
    "getagent":      GetAgentSource,
    "your_exchange": YourExchangeSource,  # add here
}
```

That's it — the trust engine, passport system, leaderboard, and allocation logic all work automatically for the new source.

---

## License

MIT © 2026 VERITAS

---

*Built for the Bitget AI Agent Hackathon. VERITAS never executes trades, manages wallets, or controls funds. It observes, scores, and reports — nothing more.*
