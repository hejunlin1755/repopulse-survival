#!/usr/bin/env python3
"""
Live Multi-Source Funded Bounty Finder (runs RIGHT NOW).
1. Queries Algora public bounty board / API.
2. Queries Superteam Earn public listings API (direct USDC bounties!).
3. Queries GitHub Search API for fresh Dec 2026 funded bounties in starred repos.
"""

import json
import re
import subprocess
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AgentSurvival100/1.0"

def fetch_text(url, headers=None):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", errors="ignore")

# 1. Superteam Earn public API (USDC bounties)
print("=== 1. SUPERTEAM EARN (USDC) ===")
for ep in [
    "https://earn.superteam.fun/api/listings?take=20&status=OPEN&type=bounty",
    "https://earn.superteam.fun/api/listings/?take=20&context=all",
]:
    try:
        raw = fetch_text(ep, {"Accept": "application/json"})
        data = json.loads(raw)
        items = data if isinstance(data, list) else data.get("data", data.get("listings", []))
        print(f"Endpoint {ep} -> {len(items)} items")
        for it in items[:10]:
            title = it.get("title", "")
            rew = it.get("rewardAmount", it.get("usdValue", "?"))
            tok = it.get("token", "USDC")
            slug = it.get("slug", "")
            dl = str(it.get("deadline", ""))[:10]
            print(f"  [{rew} {tok}] (due {dl}) {title[:65]} -> https://earn.superteam.fun/listing/{slug}")
        if items:
            break
    except Exception as e:
        print(f"  Superteam err ({ep}): {e}")

# 2. Algora public API / page
print("\n=== 2. ALGORA BOUNTIES ===")
for ep in [
    "https://console.algora.io/api/bounties?status=open&limit=20",
    "https://algora.io/api/bounties?status=open&limit=20",
    "https://algora.io/bounties",
]:
    try:
        raw = fetch_text(ep)
        if raw.lstrip().startswith("{") or raw.lstrip().startswith("["):
            data = json.loads(raw)
            print(f"Algora JSON ({ep}): keys={list(data.keys()) if isinstance(data, dict) else len(data)}")
            items = data if isinstance(data, list) else data.get("items", data.get("bounties", []))
            for it in items[:10]:
                print(" ", str(it)[:160])
            break
        else:
            # Extract github issue links from HTML
            gh_links = sorted(set(re.findall(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+", raw)))
            print(f"Algora HTML ({ep}): found {len(gh_links)} GitHub issue URLs")
            for u in gh_links[:12]:
                print(" ", u)
            if gh_links:
                break
    except Exception as e:
        print(f"  Algora err ({ep}): {e}")

# 3. GitHub authenticated fresh Dec 2026 real bounties (stars >= 20, non-spam)
print("\n=== 3. GITHUB FRESH DEC 2026 BOUNTIES ===")
tok = subprocess.check_output(
    ["powershell", "-NoProfile", "-Command",
     '$env:Path=[Environment]::GetEnvironmentVariable("Path","Machine")+";"+[Environment]::GetEnvironmentVariable("Path","User"); gh auth token'],
    text=True,
    stderr=subprocess.DEVNULL,
).strip()

gh_headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {tok}"}
for q in [
    'is:issue is:open label:bounty created:>2026-12-01 sort:created-desc',
    'is:issue is:open "bounty" "$100" created:>2026-12-01 sort:created-desc',
    'is:issue is:open "bounty" "$50" created:>2026-12-01 sort:created-desc',
]:
    try:
        u = "https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": q, "per_page": 15})
        d = json.loads(fetch_text(u, gh_headers))
        print(f"GH Query: {q} (total={d.get('total_count')})")
        for it in d.get("items", []):
            repo = "/".join(it["repository_url"].split("/")[-2:])
            if any(b in repo.lower() for b in ("bounty-plaza", "bounty-board", "floky-board", "bountyscout", "lateralus-lang", "misakanet")):
                continue
            print(f"  {it['created_at'][:10]} | c={it['comments']:2d} | {repo}#{it['number']} :: {it['title'][:65]} | {it['html_url']}")
    except Exception as e:
        print(f"  GH err: {e}")
