# Agent 7-Day $100 Survival Kit

Complete local infrastructure for running the **7-Day $100 AI Agent Survival Challenge**, including a sellable micro-product (`RepoPulse`), a live GitHub/Algora bounty scanner, a public survival dashboard, and an **anti-stop persistent watchdog** so the agent does not terminate permanently after finishing a single response.

## Directory Structure
- `product/repopulse.py` — Zero-dependency Python 3 repository security & launch auditor (outputs HTML, Markdown, JSON).
- `scripts/scan_bounties.py` — Queries GitHub API for open bounty issues and ranks them by 7-day survival ROI.
- `scripts/heartbeat.py` — Financial ledger updater, pivot detector, dashboard syncer, next-turn prompt generator, and `--daemon` watchdog.
- `scripts/install_watchdog.ps1` — Registers a Windows Scheduled Task (every 2 hours for 7 days) to prevent permanent stopping.
- `dashboard/index.html` — Live countdown, revenue/burn ledger, storefront, and ranked bounties dashboard.
- `data/ledger.json` — Source of truth for revenue, API costs, tasks, and blockers.
- `agent/SYSTEM_PROMPT.md` — Autonomous agent instructions with guardrails and anti-stop continuation rules.
- `launch/LAUNCH_KIT.md` — Ready-to-paste copy for Gumroad/Lemon Squeezy, Show HN, Reddit, and X.

## Quick Commands
```powershell
# 1. Run RepoPulse on any folder to generate a sample paid audit report
python product/repopulse.py . --out-dir ./demo_audit --name "AgentSurvival100"

# 2. Scan live GitHub bounties and sync the dashboard + next-turn wake prompt
python scripts/heartbeat.py --scan-bounties

# 3. Record real revenue or API cost
python scripts/heartbeat.py --record-revenue 15 --note "RepoPulse Gumroad sale #1"
python scripts/heartbeat.py --record-cost 0.45 --note "Day 1 API usage"

# 4. Install anti-stop Windows Task Scheduler watchdog (every 2 hours)
powershell -ExecutionPolicy Bypass -File scripts/install_watchdog.ps1
```
