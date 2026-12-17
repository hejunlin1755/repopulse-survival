#!/usr/bin/env python3
"""Check Opire, Polar, and Algora official bots + Algora public API for REAL funded open bounties."""
import json
import subprocess
import urllib.parse
import urllib.request

tok = subprocess.check_output(
    ["powershell", "-NoProfile", "-Command",
     '$env:Path=[Environment]::GetEnvironmentVariable("Path","Machine")+";"+[Environment]::GetEnvironmentVariable("Path","User"); gh auth token'],
    text=True,
    stderr=subprocess.DEVNULL,
).strip()

def gh_get(url):
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {tok}", "User-Agent": "AgentSurvival100"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

for q in [
    'is:issue is:open commenter:opire-bot[bot] sort:created-desc',
    'is:issue is:open commenter:polar-sh[bot] sort:created-desc',
    'is:issue is:open commenter:algora-pbc[bot] created:>2026-06-01 sort:created-desc',
    'is:issue is:open "algora.io/bounties" created:>2026-06-01 sort:created-desc',
]:
    try:
        d = gh_get("https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": q, "per_page": 10}))
        print(f"=== {q} (total={d.get('total_count')}) ===")
        for it in d.get("items", []):
            repo = "/".join(it["repository_url"].split("/")[-2:])
            print(f"  {it['created_at'][:10]} | c={it['comments']:3d} | {repo}#{it['number']} :: {it['title'][:65]}")
    except Exception as e:
        print(f"ERR {q}: {e}")
