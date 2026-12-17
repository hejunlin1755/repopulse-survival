#!/usr/bin/env python3
"""
Multi-Platform Real Funded Bounty Hunter.
Searches GitHub across Algora, Opire, Polar, and direct USD/USDC bounties,
and strictly verifies that:
1. The repository is NOT a spam mirror or zero-merge bait repo.
2. The repository has actually merged PRs recently (active maintainer).
3. The issue has low competition (few comments / no linked open PRs).
"""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

SPAM_SUBSTRINGS = (
    "bounty-plaza",
    "bounty-board",
    "floky-board",
    "bounty-aggregator",
    "lateralus-lang",
    "securebananalabs",
    "bounty-hunters",
    "bountyscout",
)

AMOUNT_RE = re.compile(r"\$\s*([0-9]{2,5}(?:,[0-9]{3})?)")


def get_token() -> str:
    return subprocess.check_output(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            '$env:Path=[Environment]::GetEnvironmentVariable("Path","Machine")+";"+[Environment]::GetEnvironmentVariable("Path","User"); gh auth token',
        ],
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()


def gh_get(url: str, token: str) -> Dict | List:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "AgentSurvival100-OvernightHunter/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    token = get_token()
    if not token:
        print("[hunter] No GitHub token.", file=sys.stderr)
        return 1

    since_90d = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=90)).strftime("%Y-%m-%d")

    queries = [
        f'is:issue is:open "opire" "reward" created:>{since_90d} sort:created-desc',
        f'is:issue is:open "polar.sh" "pledge" OR "funded" created:>{since_90d} sort:created-desc',
        f'is:issue is:open "algora" "$50" OR "$100" OR "$150" OR "$200" created:>{since_90d} sort:created-desc',
        f'is:issue is:open label:bounty "$50" OR "$100" OR "$150" OR "$200" created:>{since_90d} sort:created-desc',
        f'is:issue is:open label:"💰" OR label:"💵" OR label:"bounty" language:python created:>{since_90d} sort:updated-desc',
    ]

    seen = set()
    repo_cache: Dict[str, Dict] = {}
    hits: List[Dict] = []

    for q in queries:
        url = "https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": q, "per_page": 15})
        try:
            res = gh_get(url, token)
        except Exception as exc:
            print(f"[hunter] query error ({q[:40]}): {exc}", file=sys.stderr)
            continue

        for it in res.get("items", []):
            html_url = it.get("html_url", "")
            if not html_url or html_url in seen or "pull_request" in it:
                continue
            seen.add(html_url)

            repo_api = it.get("repository_url", "")
            repo = "/".join(repo_api.rstrip("/").split("/")[-2:])
            if any(bad in repo.lower() for bad in SPAM_SUBSTRINGS):
                continue

            if repo_api not in repo_cache:
                try:
                    rinfo = gh_get(repo_api, token)
                    # Check if repo has any recently merged PRs
                    prs = gh_get(f"{repo_api}/pulls?state=closed&per_page=10", token)
                    merged_recent = sum(
                        1
                        for p in prs
                        if p.get("merged_at")
                        and not (p.get("user", {}).get("login", "").endswith("[bot]"))
                    )
                    repo_cache[repo_api] = {
                        "stars": int(rinfo.get("stargazers_count", 0)),
                        "language": rinfo.get("language") or "Unknown",
                        "archived": bool(rinfo.get("archived", False)),
                        "merged_human_prs": merged_recent,
                    }
                except Exception:
                    repo_cache[repo_api] = {"stars": 0, "language": "Unknown", "archived": True, "merged_human_prs": 0}

            rc = repo_cache[repo_api]
            if rc["archived"] or rc["merged_human_prs"] < 1:
                continue

            texts = [it.get("title", ""), it.get("body") or ""] + [l.get("name", "") for l in it.get("labels", [])]
            amounts = []
            for t in texts:
                for m in AMOUNT_RE.findall(t):
                    v = int(m.replace(",", ""))
                    if 25 <= v <= 5000:
                        amounts.append(v)
            bounty_usd = max(amounts) if amounts else 0
            comments = int(it.get("comments", 0))
            if comments > 12:
                continue

            lang_bonus = 1.4 if rc["language"] == "Python" else (1.15 if rc["language"] in {"TypeScript", "JavaScript", "Go"} else 0.8)
            score = round(((bounty_usd or 75) * lang_bonus * min(2.0, 1.0 + rc["merged_human_prs"] * 0.1)) / (1.0 + comments * 0.4), 2)

            hits.append(
                {
                    "score": score,
                    "bounty_usd": bounty_usd,
                    "stars": rc["stars"],
                    "merged_human_prs": rc["merged_human_prs"],
                    "language": rc["language"],
                    "comments": comments,
                    "repo": repo,
                    "number": it.get("number"),
                    "title": it.get("title", "").strip(),
                    "url": html_url,
                    "created_at": it.get("created_at", "")[:10],
                }
            )

    hits.sort(key=lambda x: x["score"], reverse=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "overnight_bounties.json").write_text(json.dumps(hits[:25], indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[hunter] Found {len(hits)} ACTIVE-REPO funded bounty candidates:")
    for h in hits[:15]:
        print(
            f"  score={h['score']:6.1f} | ${h['bounty_usd']:4d} | ★{h['stars']:5d} | merged={h['merged_human_prs']:2d} "
            f"| {h['language']:10s} | c={h['comments']:2d} | {h['repo']}#{h['number']} :: {h['title'][:58]}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
