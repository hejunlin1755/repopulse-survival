#!/usr/bin/env python3
"""Fetch full details of open Superteam Earn USDC bounties due within 10 days."""
import json
import urllib.request

UA = "Mozilla/5.0 AgentSurvival100/1.0"

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

# Check all open listings (bounties + projects)
data = get_json("https://earn.superteam.fun/api/listings/?take=50&context=all")
items = data if isinstance(data, list) else data.get("data", data.get("listings", []))
print(f"Total open Superteam Earn listings returned: {len(items)}")

for it in items:
    slug = it.get("slug", "")
    title = it.get("title", "")
    rew = it.get("rewardAmount", it.get("usdValue", "?"))
    tok = it.get("token", "")
    dl = str(it.get("deadline", ""))[:10]
    t = it.get("type", "")
    subs = it.get("_count", {}).get("Submission", it.get("submissionsCount", "?"))
    print(f"- [{rew} {tok}] ({t}) due={dl} subs={subs} | {title} | https://earn.superteam.fun/listing/{slug}")

# Fetch full description of the top 2 due before Dec 25
for slug in [
    "build-an-autonomous-capital-agent-on-solana-and-compete-for-dollar500-in-rewards",
    "a-deep-dive-into-how-non-web3-businesses-can-raise-funds-on-solana",
]:
    print("\n" + "=" * 72)
    print("DETAIL:", slug)
    try:
        detail = get_json(f"https://earn.superteam.fun/api/listings/details/{slug}")
        print("KEYS:", list(detail.keys()) if isinstance(detail, dict) else type(detail))
        desc = detail.get("description", "")
        print("REWARDS:", detail.get("rewards"), "| TOKEN:", detail.get("token"), "| DEADLINE:", detail.get("deadline"))
        print("DESCRIPTION (first 1500 chars):\n", desc[:1500])
    except Exception as e:
        print("Detail err:", e)
