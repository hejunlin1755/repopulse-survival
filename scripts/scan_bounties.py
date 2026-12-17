#!/usr/bin/env python3
"""
Live GitHub / Algora Bounty Scanner & ROI Ranker.
Queries GitHub's public Search Issues API (uses GITHUB_TOKEN env var if set for higher rate limits),
extracts estimated USD bounty amounts, filters for low-competition open issues, and ranks them by
7-day survival ROI.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

QUERIES = [
    'is:issue is:open label:"💎 Bounty" sort:created-desc',
    'is:issue is:open "algora.io" "$50" OR "$100" OR "$150" OR "$200" sort:created-desc',
    'is:issue is:open label:bounty "algora" sort:created-desc',
]

SPAM_REPO_SUBSTRINGS = (
    "bounty-plaza",
    "bounty-board",
    "floky-board",
    "bounty-aggregator",
)

AMOUNT_RE = re.compile(r"\$\s*([0-9]{2,5}(?:,[0-9]{3})?)")


def fetch_github_issues(query: str, per_page: int = 20) -> List[Dict]:
    url = (
        "https://api.github.com/search/issues?"
        + urllib.parse.urlencode({"q": query, "per_page": per_page})
    )
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "AgentSurvival100-BountyScanner/1.0",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            return payload.get("items", [])
    except urllib.error.HTTPError as exc:
        print(f"[scan_bounties] GitHub HTTP {exc.code} for query: {query}", file=sys.stderr)
        return []
    except Exception as exc:
        print(f"[scan_bounties] Network error: {exc}", file=sys.stderr)
        return []


def extract_bounty_usd(item: Dict) -> int:
    texts = [item.get("title", ""), item.get("body") or ""]
    for lbl in item.get("labels", []):
        texts.append(lbl.get("name", ""))
    candidates: List[int] = []
    for txt in texts:
        for m in AMOUNT_RE.findall(txt):
            val = int(m.replace(",", ""))
            if 20 <= val <= 5000:
                candidates.append(val)
    return max(candidates) if candidates else 50


def compute_roi_score(bounty_usd: int, comments: int, age_days: float) -> float:
    # Prefer $50-$300 bounties (realistic 7-day scope), low competition (<8 comments), fresh (<30 days)
    capped_value = min(bounty_usd, 300)
    competition_penalty = 1.0 + (comments * 0.35)
    freshness_factor = 1.3 if age_days <= 7 else (1.0 if age_days <= 30 else 0.55)
    return round((capped_value * freshness_factor) / competition_penalty, 2)


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    seen_urls = set()
    ranked: List[Dict] = []
    now = dt.datetime.now(dt.timezone.utc)

    for q in QUERIES:
        for item in fetch_github_issues(q):
            url = item.get("html_url", "")
            if not url or url in seen_urls or "pull_request" in item:
                continue
            seen_urls.add(url)

            repo_url = item.get("repository_url", "")
            repo = "/".join(repo_url.rstrip("/").split("/")[-2:]) if repo_url else "unknown/repo"
            if any(bad in repo.lower() for bad in SPAM_REPO_SUBSTRINGS):
                continue
            created_str = item.get("created_at", "")
            try:
                created_dt = dt.datetime.fromisoformat(created_str.replace("Z", "+00:00"))
                age_days = max(0.0, (now - created_dt).total_seconds() / 86400.0)
            except Exception:
                age_days = 30.0

            bounty_usd = extract_bounty_usd(item)
            comments = int(item.get("comments", 0))
            roi_score = compute_roi_score(bounty_usd, comments, age_days)

            ranked.append(
                {
                    "roi_score": roi_score,
                    "bounty_usd": bounty_usd,
                    "comments": comments,
                    "age_days": round(age_days, 1),
                    "repo": repo,
                    "title": item.get("title", "").strip(),
                    "url": url,
                    "created_at": created_str,
                    "labels": [l.get("name", "") for l in item.get("labels", [])],
                }
            )

    ranked.sort(key=lambda x: x["roi_score"], reverse=True)
    top = ranked[:30]

    (DATA_DIR / "bounties_ranked.json").write_text(
        json.dumps(
            {
                "scanned_at_utc": now.isoformat(timespec="seconds"),
                "count": len(top),
                "bounties": top,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    md_lines = [
        f"# Ranked Live Open-Source Bounties ({now.isoformat(timespec='seconds')})",
        "",
        "| ROI | Est. USD | Comments | Age (d) | Repo | Issue |",
        "| ---: | ---: | ---: | ---: | :--- | :--- |",
    ]
    for b in top[:20]:
        title_safe = b["title"].replace("|", "/")
        md_lines.append(
            f"| {b['roi_score']} | ${b['bounty_usd']} | {b['comments']} | {b['age_days']} | `{b['repo']}` | [{title_safe}]({b['url']}) |"
        )
    (DATA_DIR / "bounties_ranked.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"[scan_bounties] Found {len(top)} unique open bounty issues.")
    for b in top[:5]:
        print(f"  - ROI={b['roi_score']:6.2f} | ${b['bounty_usd']:4d} | comments={b['comments']:2d} | {b['repo']} :: {b['title'][:60]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
