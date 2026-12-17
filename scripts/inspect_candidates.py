#!/usr/bin/env python3
"""Inspect candidate bounty issues + comments + existing open PRs cleanly."""
import json
import subprocess
import urllib.request
from pathlib import Path

tok = subprocess.check_output(
    ["powershell", "-NoProfile", "-Command",
     '$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User"); gh auth token'],
    text=True,
).strip()

def get(url):
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {tok}", "User-Agent": "AgentSurvival100"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

targets = [
    ("bad-antics/lateralus-lang", 2091),
    ("agenticgigs/skills", 12),
]

for repo, num in targets:
    print("=" * 72)
    print(f"ISSUE: {repo}#{num}")
    iss = get(f"https://api.github.com/repos/{repo}/issues/{num}")
    print("TITLE:", iss.get("title"))
    print("STATE:", iss.get("state"), "| LABELS:", [l["name"] for l in iss.get("labels", [])])
    print("BODY:", (iss.get("body") or "")[:500].replace("\r", ""))
    comments = get(f"https://api.github.com/repos/{repo}/issues/{num}/comments")
    for c in comments[:5]:
        print(f"  COMMENT({c['user']['login']}):", (c.get("body") or "")[:300].replace("\r", "").replace("\n", " "))
