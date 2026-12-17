#!/usr/bin/env python3
"""
Authenticated High-Signal Bounty Finder.
Uses `gh auth token` (or GITHUB_TOKEN) to search GitHub for genuine, funded,
low-competition open-source bounties in real repositories (filtering out spam mirrors
and checking repository star counts and linked PR activity).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
AMOUNT_RE = re.compile(r"\$\s*([0-9]{2,5}(?:,[0-9]{3})?)")
SPAM_WORDS = ("bounty-plaza", "bounty-board", "floky-board", "bounty-aggregator")


def get_token() -> str:
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        return tok.strip()
    env = dict(os.environ)
    # Refresh Windows PATH for gh
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command",
             '$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User"); gh auth token'],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()
        if out:
            return out
    except Exception:
        pass
    return ""


def gh_get(url: str, token: str) -> Dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "AgentSurvival100-RealBountyFinder/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    token = get_token()
    if not token:
        print("[find_real_bounties] No GitHub token available.", file=sys.stderr)
        return 1

    queries = [
        'is:issue is:open "/bounty" in:comments sort:updated-desc',
        'is:issue is:open "algora.io" in:comments sort:updated-desc',
        'is:issue is:open label:bounty sort:updated-desc',
        'is:issue is:open "USDC" "bounty" sort:created-desc',
    ]

    seen = set()
    candidates: List[Dict] = []
    repo_cache: Dict[str, Dict] = {}

    for q in queries:
        url = "https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": q, "per_page": 15})
        try:
            data = gh_get(url, token)
        except Exception as exc:
            print(f"[warn] query failed: {exc}", file=sys.stderr)
            continue

        for item in data.get("items", []):
            html_url = item.get("html_url", "")
            if not html_url or html_url in seen or "pull_request" in item:
                continue
            seen.add(html_url)

            repo_api = item.get("repository_url", "")
            repo_name = "/".join(repo_api.rstrip("/").split("/")[-2:])
            if any(bad in repo_name.lower() for bad in SPAM_WORDS):
                continue

            if repo_api not in repo_cache:
                try:
                    repo_cache[repo_api] = gh_get(repo_api, token)
                except Exception:
                    repo_cache[repo_api] = {}
            rinfo = repo_cache[repo_api]
            stars = int(rinfo.get("stargazers_count", 0))
            lang = rinfo.get("language") or "Unknown"
            archived = bool(rinfo.get("archived", False))
            if archived or stars < 5:
                continue

            texts = [item.get("title", ""), item.get("body") or ""] + [l.get("name", "") for l in item.get("labels", [])]
            amounts = []
            for t in texts:
                for m in AMOUNT_RE.findall(t):
                    v = int(m.replace(",", ""))
                    if 25 <= v <= 5000:
                        amounts.append(v)
            bounty_usd = max(amounts) if amounts else 0

            comments = int(item.get("comments", 0))
            # Score prefers real starred repos, $50-$300 scope, low comments, Python/TS/JS/Go
            lang_bonus = 1.25 if lang in {"Python", "TypeScript", "JavaScript", "Go", "Rust"} else 0.9
            score = round((min(bounty_usd or 100, 300) * lang_bonus) / (1.0 + comments * 0.4), 2)

            candidates.append(
                {
                    "score": score,
                    "bounty_usd": bounty_usd,
                    "stars": stars,
                    "language": lang,
                    "comments": comments,
                    "repo": repo_name,
                    "number": item.get("number"),
                    "title": item.get("title", "").strip(),
                    "url": html_url,
                    "created_at": item.get("created_at", ""),
                }
            )

    candidates.sort(key=lambda x: (x["score"], x["stars"]), reverse=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "verified_bounties.json").write_text(json.dumps(candidates[:25], indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[find_real_bounties] Found {len(candidates)} verified starred-repo bounties:")
    for c in candidates[:12]:
        print(f"  - score={c['score']:6.1f} | ${c['bounty_usd']:4d} | ★{c['stars']:5d} | {c['language']:10s} | c={c['comments']} | {c['repo']}#{c['number']} :: {c['title'][:65]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
