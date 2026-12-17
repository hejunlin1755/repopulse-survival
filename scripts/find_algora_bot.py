#!/usr/bin/env python3
"""Query real Algora-funded bounties via GitHub commenter:algora-pbc[bot] and Algora API."""
import json
import subprocess
import urllib.parse
import urllib.request

tok = subprocess.check_output(
    ["powershell", "-NoProfile", "-Command",
     '$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User"); gh auth token'],
    text=True,
).strip()

def get(url, auth=True):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "AgentSurvival100"}
    if auth and tok:
        headers["Authorization"] = f"Bearer {tok}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

# 1. Exact GitHub issues where algora-pbc[bot] posted a real bounty!
for q in [
    'is:issue is:open commenter:algora-pbc[bot] sort:created-desc',
    'is:issue is:open commenter:algora-pbc[bot] comments:<5 sort:updated-desc',
]:
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": q, "per_page": 15})
    d = get(url)
    print(f"=== {q} (total={d.get('total_count')}) ===")
    for it in d.get("items", []):
        repo = "/".join(it["repository_url"].split("/")[-2:])
        print(f"  {repo}#{it['number']} | c={it['comments']} | {it['created_at'][:10]} | {it['title'][:65]} | {it['html_url']}")
