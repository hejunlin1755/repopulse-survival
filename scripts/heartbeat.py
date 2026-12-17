#!/usr/bin/env python3
"""
Autonomous Survival Heartbeat & Anti-Stop Watchdog Engine.

Solves the "agent stops permanently after finishing one response" problem by:
1. Maintaining persistent state in data/ledger.json and state/checkpoint.json.
2. Running on a recurring schedule (Task Scheduler / cron / --daemon watchdog).
3. Evaluating survival status, budget burn rate, pivot triggers, and next highest-ROI task.
4. Regenerating dashboard/data.js and state/next_turn_prompt.txt on every tick.
5. Optionally invoking an external agent CLI command (--wake-cmd) if the goal is not yet met.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATE_DIR = BASE_DIR / "state"
DASHBOARD_DIR = BASE_DIR / "dashboard"
LEDGER_PATH = DATA_DIR / "ledger.json"
BOUNTIES_PATH = DATA_DIR / "bounties_ranked.json"
CHECKPOINT_PATH = STATE_DIR / "checkpoint.json"
PROMPT_PATH = STATE_DIR / "next_turn_prompt.txt"
LOCK_PATH = STATE_DIR / "heartbeat.lock"


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def recompute_ledger(ledger: Dict[str, Any]) -> Dict[str, Any]:
    gross = round(sum(float(t.get("amount_usd", 0)) for t in ledger.get("transactions", []) if t.get("type") == "revenue"), 2)
    cost = round(sum(float(t.get("amount_usd", 0)) for t in ledger.get("transactions", []) if t.get("type") == "cost"), 2)
    ledger["gross_revenue_usd"] = gross
    ledger["api_cost_usd"] = cost
    ledger["net_profit_usd"] = round(gross - cost, 2)

    target = float(ledger.get("target_net_usd", 100.0))
    deadline = dt.datetime.fromisoformat(ledger["deadline_utc"])
    now = dt.datetime.now(dt.timezone.utc)
    hours_left = max(0.0, (deadline - now).total_seconds() / 3600.0)

    if ledger["net_profit_usd"] >= target:
        ledger["status"] = "SURVIVED_GOAL_COMPLETE"
    elif hours_left <= 0:
        ledger["status"] = "EXPIRED"
    elif ledger.get("blockers"):
        ledger["status"] = "AWAITING_DAY0_PAYMENT_AND_AUTH"
    else:
        ledger["status"] = "ACTIVE_SURVIVAL_LOOP"
    return ledger


def rank_tasks(tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ranked = []
    for t in tasks:
        if t.get("status") in {"done", "skipped"}:
            continue
        expected = float(t.get("expected_usd", 0))
        prob = float(t.get("probability", 0.1))
        denom = max(0.25, float(t.get("est_hours", 1.0)) + float(t.get("est_token_usd", 0.5)))
        score = round((expected * prob) / denom, 2)
        item = dict(t)
        item["roi_priority"] = score
        ranked.append(item)
    ranked.sort(key=lambda x: x["roi_priority"], reverse=True)
    return ranked


def sync_dashboard(ledger: Dict[str, Any], bounties_payload: Dict[str, Any]) -> None:
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "ledger": ledger,
        "bounties": bounties_payload.get("bounties", []),
    }
    js_content = "window.SURVIVAL_DATA = " + json.dumps(payload, indent=2, ensure_ascii=False) + ";\n"
    (DASHBOARD_DIR / "data.js").write_text(js_content, encoding="utf-8")


def write_checkpoint_and_prompt(ledger: Dict[str, Any], bounties_payload: Dict[str, Any]) -> Dict[str, Any]:
    now = dt.datetime.now(dt.timezone.utc)
    started = dt.datetime.fromisoformat(ledger["started_at_utc"])
    deadline = dt.datetime.fromisoformat(ledger["deadline_utc"])
    elapsed_days = max(0.0, (now - started).total_seconds() / 86400.0)
    hours_left = max(0.0, (deadline - now).total_seconds() / 3600.0)
    gap_usd = round(max(0.0, float(ledger["target_net_usd"]) - float(ledger["net_profit_usd"])), 2)
    budget_left = round(max(0.0, float(ledger["max_api_budget_usd"]) - float(ledger["api_cost_usd"])), 2)

    pivot_alert = elapsed_days >= 3.0 and float(ledger["gross_revenue_usd"]) <= 0.0
    next_tasks = rank_tasks(ledger.get("tasks", []))
    top_bounties = bounties_payload.get("bounties", [])[:5]

    checkpoint = {
        "heartbeat_utc": now.isoformat(timespec="seconds"),
        "status": ledger["status"],
        "elapsed_days": round(elapsed_days, 2),
        "hours_left": round(hours_left, 2),
        "net_profit_usd": ledger["net_profit_usd"],
        "gap_to_target_usd": gap_usd,
        "api_budget_left_usd": budget_left,
        "pivot_alert": pivot_alert,
        "next_recommended_task": next_tasks[0] if next_tasks else None,
        "should_continue": ledger["status"] not in {"SURVIVED_GOAL_COMPLETE", "EXPIRED"} and budget_left > 0,
    }
    save_json(CHECKPOINT_PATH, checkpoint)

    # Generate next-turn wake-up prompt so an agent never stops permanently after one reply
    bounty_lines = "\n".join(
        f"- [ROI {b['roi_score']}] ${b['bounty_usd']} ({b['comments']} comments) {b['repo']}: {b['title']} ({b['url']})"
        for b in top_bounties
    ) or "- None scanned yet."

    blocker_lines = "\n".join(f"- {b}" for b in ledger.get("blockers", [])) or "- None"

    prompt_text = f"""[AUTONOMOUS SURVIVAL HEARTBEAT — DO NOT STOP UNTIL GOAL COMPLETE]
Timestamp (UTC): {checkpoint['heartbeat_utc']}
Status: {checkpoint['status']}
Time Remaining: {checkpoint['hours_left']} hours (Day {checkpoint['elapsed_days']:.1f}/7)
Net Profit: ${ledger['net_profit_usd']:.2f} / ${ledger['target_net_usd']:.2f} (Gap: ${gap_usd:.2f})
API Budget Remaining: ${budget_left:.2f} / ${ledger['max_api_budget_usd']:.2f}
Pivot Triggered (Day >= 3 & $0 rev): {pivot_alert}

Active Blockers:
{blocker_lines}

Next Highest-ROI Task:
{json.dumps(checkpoint['next_recommended_task'], ensure_ascii=False) if checkpoint['next_recommended_task'] else 'Select a new bounty or distribution action.'}

Top Live Bounties:
{bounty_lines}

Instructions for this cycle:
1. Check if blockers are resolved; if still blocked on human KYC/payment/auth, do not fabricate revenue — work only on verifiable code/bounty prep and report status.
2. Execute ONE concrete high-ROI deliverable (PR, audit demo, product improvement, or distribution asset).
3. Update data/ledger.json and re-run scripts/heartbeat.py before ending this turn.
"""
    PROMPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROMPT_PATH.write_text(prompt_text, encoding="utf-8")
    return checkpoint


def run_once(args: argparse.Namespace) -> int:
    ledger = load_json(LEDGER_PATH, {})
    if not ledger:
        print(f"[heartbeat] Missing ledger at {LEDGER_PATH}", file=sys.stderr)
        return 1

    now_iso = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    if args.record_revenue is not None:
        ledger.setdefault("transactions", []).append(
            {
                "timestamp_utc": now_iso,
                "type": "revenue",
                "amount_usd": float(args.record_revenue),
                "note": args.note or "Recorded revenue",
            }
        )
    if args.record_cost is not None:
        ledger.setdefault("transactions", []).append(
            {
                "timestamp_utc": now_iso,
                "type": "cost",
                "amount_usd": float(args.record_cost),
                "note": args.note or "API/compute cost",
            }
        )
    if args.log:
        started = dt.datetime.fromisoformat(ledger["started_at_utc"])
        day_num = max(1, int((dt.datetime.now(dt.timezone.utc) - started).total_seconds() // 86400) + 1)
        ledger.setdefault("daily_logs", []).append(
            {"timestamp_utc": now_iso, "day": day_num, "event": args.log}
        )

    if args.scan_bounties:
        subprocess.run([sys.executable, str(BASE_DIR / "scripts" / "scan_bounties.py")], check=False)

    if args.check_wallet and (BASE_DIR / "data" / "wallet_public.json").exists():
        subprocess.run([sys.executable, str(BASE_DIR / "scripts" / "wallet_dpapi.py"), "check-balance"], check=False)
        wb = load_json(DATA_DIR / "wallet_balance.json", {})
        if wb:
            ledger["onchain_balance"] = wb

    ledger = recompute_ledger(ledger)
    save_json(LEDGER_PATH, ledger)

    bounties_payload = load_json(BOUNTIES_PATH, {"bounties": []})
    sync_dashboard(ledger, bounties_payload)
    checkpoint = write_checkpoint_and_prompt(ledger, bounties_payload)

    print(
        f"[heartbeat] status={checkpoint['status']} | net=${checkpoint['net_profit_usd']:.2f} "
        f"| gap=${checkpoint['gap_to_target_usd']:.2f} | hours_left={checkpoint['hours_left']} "
        f"| should_continue={checkpoint['should_continue']}"
    )

    if args.wake_cmd and checkpoint["should_continue"]:
        print(f"[heartbeat] Waking agent via: {args.wake_cmd}")
        subprocess.run(args.wake_cmd, shell=True, check=False)

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Agent Survival Heartbeat & Anti-Stop Watchdog")
    parser.add_argument("--record-revenue", type=float, default=None, help="Record USD revenue")
    parser.add_argument("--record-cost", type=float, default=None, help="Record USD API/compute cost")
    parser.add_argument("--note", type=str, default="", help="Transaction note")
    parser.add_argument("--log", type=str, default="", help="Append an event to daily_logs")
    parser.add_argument("--scan-bounties", action="store_true", help="Refresh GitHub bounties before syncing")
    parser.add_argument("--check-wallet", action="store_true", help="Check read-only on-chain USDC balance")
    parser.add_argument("--daemon", action="store_true", help="Run continuously so the loop never stops permanently")
    parser.add_argument("--interval", type=int, default=3600, help="Seconds between ticks in --daemon mode")
    parser.add_argument("--wake-cmd", type=str, default="", help="Optional shell command to wake an external agent CLI")
    args = parser.parse_args()

    if not args.daemon:
        return run_once(args)

    # Anti-stop persistent daemon with crash recovery
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    LOCK_PATH.write_text(str(os.getpid()), encoding="utf-8")
    print(f"[heartbeat] Watchdog daemon started (PID={os.getpid()}, interval={args.interval}s)")
    try:
        while True:
            try:
                run_once(args)
                cp = load_json(CHECKPOINT_PATH, {})
                if not cp.get("should_continue", True):
                    print(f"[heartbeat] Stopping daemon cleanly: status={cp.get('status')}")
                    break
            except Exception as exc:
                print(f"[heartbeat] Tick error (recovering in 60s): {exc}", file=sys.stderr)
                time.sleep(60)
                continue
            time.sleep(max(30, args.interval))
    finally:
        if LOCK_PATH.exists():
            LOCK_PATH.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
