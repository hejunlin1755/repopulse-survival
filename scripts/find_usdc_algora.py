#!/usr/bin/env python3
"""Search GitHub specifically for directly funded Algora & Base/EVM USDC bounties."""
import json
import subprocess
import urllib.parse
import urllib.request

tok = subprocess.check_output(
    ["powershell", "-NoProfile", "-Command",
     '$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User"); gh auth token'],
    text=True,
).strip()

def get(u):
    req = urllib.request.Request(
        u,
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {tok}", "User-Agent": "AgentSurvival100"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

queries = [
    'is:issue is:open "bounty" "algora.io" sort:created-desc',
    'is:issue is:open "USDC" "Base" "bounty" sort:created-desc',
    'is:issue is:open "USDC" "PR" "bounty" sort:created-desc',
]

for q in queries:
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": q, "per_page": 10})
    d = get(url)
    print(f"=== QUERY: {q} (total={d.get('total_count')}) ===")
    for it in d.get("items", []):
        repo = "/".join(it["repository_url"].split("/")[-2:])
        if any(bad in repo.lower() for bad in ("bounty-plaza", "bounty-board", "floky-board")):
            continue
        print(f"  {repo}#{it['number']} | c={it['comments']} | {it['created_at'][:10]} | {it['title'][:68]} | {it['html_url']}")
