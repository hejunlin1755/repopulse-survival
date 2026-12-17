#!/usr/bin/env python3
"""
RepoPulse — Zero-Dependency Repository Security, Hygiene & Launch-Readiness Auditor.
Scans any local codebase for hardcoded secrets, risky code patterns, large binaries,
missing launch essentials, and technical debt, generating JSON, Markdown, and
standalone interactive HTML audit reports.

Usage:
    python repopulse.py <target_dir> [--out-dir ./audit_out] [--name "Project"]
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Tuple

VERSION = "1.0.0"

IGNORE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "target",
    "vendor",
    ".idea",
    ".vscode",
    ".mypy_cache",
    ".pytest_cache",
}

TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs",
    ".go", ".rs", ".java", ".kt", ".cs", ".cpp", ".c", ".h", ".hpp",
    ".rb", ".php", ".swift", ".scala", ".sh", ".bash", ".zsh", ".ps1",
    ".html", ".htm", ".css", ".scss", ".less", ".vue", ".svelte",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".env",
    ".xml", ".sql", ".md", ".txt", ".dockerfile", ".tf", ".hcl",
}

SECRET_RULES: List[Tuple[str, str, re.Pattern[str]]] = [
    ("AWS Access Key ID", "CRITICAL", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub Personal Access Token", "CRITICAL", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}\b")),
    ("OpenAI / Anthropic API Key", "CRITICAL", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}\b")),
    ("Stripe Live Secret Key", "CRITICAL", re.compile(r"\bsk_live_[0-9a-zA-Z]{24,}\b")),
    ("Private Key Block", "CRITICAL", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    ("Generic Hardcoded Secret", "HIGH", re.compile(r"(?i)\b(?:api_key|apikey|secret_key|access_token|auth_token|password)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]")),
]

CODE_RISK_RULES: List[Tuple[str, str, str, re.Pattern[str]]] = [
    ("Dynamic Code Execution (eval/exec)", "HIGH", "Avoid eval()/exec() on untrusted input; use safe parsers.", re.compile(r"\b(?:eval|exec)\s*\(")),
    ("Subprocess Shell Injection Risk", "HIGH", "Avoid shell=True with dynamic arguments; pass a list of args instead.", re.compile(r"\bshell\s*=\s*True\b")),
    ("Unsafe Pickle Deserialization", "HIGH", "pickle.loads/load can execute arbitrary code; prefer JSON.", re.compile(r"\bpickle\.(?:loads|load)\s*\(")),
    ("TLS Certificate Verification Disabled", "MEDIUM", "Setting verify=False exposes traffic to MITM attacks.", re.compile(r"\bverify\s*=\s*False\b")),
    ("Wildcard Network Binding (0.0.0.0)", "LOW", "Ensure 0.0.0.0 binding is intentional and firewalled in production.", re.compile(r"['\"]0\.0\.0\.0['\"]")),
    ("Dangerous HTML Injection (innerHTML / dangerouslySetInnerHTML)", "MEDIUM", "Sanitize untrusted HTML before DOM injection to prevent XSS.", re.compile(r"\b(?:innerHTML|dangerouslySetInnerHTML)\b")),
]

DEBT_PATTERN = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")

ESSENTIAL_FILES = [
    ("README", ["README.md", "README.rst", "README.txt", "readme.md"]),
    ("LICENSE", ["LICENSE", "LICENSE.md", "LICENSE.txt"]),
    (".gitignore", [".gitignore"]),
    ("CI Workflow", [".github/workflows", ".gitlab-ci.yml", "Jenkinsfile", ".circleci"]),
    ("Tests", ["tests", "test", "__tests__", "spec"]),
]


@dataclass
class Finding:
    category: str
    severity: str
    title: str
    file: str
    line: int
    snippet: str
    recommendation: str


def is_text_file(path: Path) -> bool:
    name_lower = path.name.lower()
    if name_lower in {"dockerfile", "makefile", ".env", ".env.local", ".env.production", ".gitignore"}:
        return True
    return path.suffix.lower() in TEXT_EXTENSIONS


def mask_snippet(text: str) -> str:
    clean = text.strip()
    if len(clean) > 120:
        clean = clean[:117] + "..."
    # Redact middle of long token-like substrings so reports never leak full secrets
    return re.sub(r"([A-Za-z0-9_\-]{6})[A-Za-z0-9_\-]{12,}([A-Za-z0-9_\-]{4})", r"\1***REDACTED***\2", clean)


def scan_repository(target_dir: Path, project_name: str | None = None) -> Dict:
    target_dir = target_dir.resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        raise FileNotFoundError(f"Target directory does not exist: {target_dir}")

    name = project_name or target_dir.name
    findings: List[Finding] = []
    lang_loc: Dict[str, int] = {}
    largest_files: List[Tuple[int, str]] = []
    large_binaries: List[Tuple[int, str]] = []
    total_files = 0
    total_loc = 0
    debt_count = 0

    # Check launch essentials
    essentials_status: Dict[str, bool] = {}
    for label, candidates in ESSENTIAL_FILES:
        found = any((target_dir / c).exists() for c in candidates)
        essentials_status[label] = found
        if not found:
            findings.append(
                Finding(
                    category="Launch Hygiene",
                    severity="LOW" if label in {"CI Workflow", "Tests"} else "MEDIUM",
                    title=f"Missing {label}",
                    file=".",
                    line=0,
                    snippet=f"Expected one of: {', '.join(candidates)}",
                    recommendation=f"Add {label} before shipping or open-sourcing the repository.",
                )
            )

    # Check if .env exists at root
    for env_name in [".env", ".env.production", ".env.local"]:
        env_path = target_dir / env_name
        if env_path.exists():
            findings.append(
                Finding(
                    category="Secrets",
                    severity="HIGH",
                    title=f"Environment file present ({env_name})",
                    file=env_name,
                    line=1,
                    snippet="Ensure this file is listed in .gitignore and never committed.",
                    recommendation="Add .env* to .gitignore and provide .env.example instead.",
                )
            )

    for root, dirs, files in os.walk(target_dir):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith(".git")]
        for fname in files:
            fpath = Path(root) / fname
            rel = str(fpath.relative_to(target_dir)).replace("\\", "/")
            total_files += 1
            try:
                size = fpath.stat().st_size
            except OSError:
                continue

            if size > 5 * 1024 * 1024:
                large_binaries.append((size, rel))
                findings.append(
                    Finding(
                        category="Repository Bloat",
                        severity="LOW",
                        title=f"Large file ({size / (1024 * 1024):.1f} MB)",
                        file=rel,
                        line=0,
                        snippet=f"{size:,} bytes",
                        recommendation="Move large binaries to Git LFS, Releases, or object storage.",
                    )
                )

            if not is_text_file(fpath) or size > 2 * 1024 * 1024:
                continue

            try:
                content = fpath.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            lines = content.splitlines()
            loc = len(lines)
            total_loc += loc
            ext = fpath.suffix.lower() or fpath.name.lower()
            lang_loc[ext] = lang_loc.get(ext, 0) + loc
            largest_files.append((loc, rel))

            for idx, line in enumerate(lines, start=1):
                for title, sev, pat in SECRET_RULES:
                    if pat.search(line):
                        findings.append(
                            Finding(
                                category="Secrets",
                                severity=sev,
                                title=title,
                                file=rel,
                                line=idx,
                                snippet=mask_snippet(line),
                                recommendation="Rotate this credential immediately and load it from environment variables.",
                            )
                        )
                for title, sev, rec, pat in CODE_RISK_RULES:
                    if pat.search(line):
                        findings.append(
                            Finding(
                                category="Code Security",
                                severity=sev,
                                title=title,
                                file=rel,
                                line=idx,
                                snippet=mask_snippet(line),
                                recommendation=rec,
                            )
                        )
                if DEBT_PATTERN.search(line):
                    debt_count += 1

    # Scoring (start at 100, deduct by severity with caps)
    sev_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in findings:
        sev_counts[f.severity] = sev_counts.get(f.severity, 0) + 1

    deduction = (
        min(sev_counts["CRITICAL"] * 25, 60)
        + min(sev_counts["HIGH"] * 10, 30)
        + min(sev_counts["MEDIUM"] * 4, 20)
        + min(sev_counts["LOW"] * 2, 10)
    )
    score = max(0, 100 - deduction)
    grade = (
        "A" if score >= 90 else
        "B" if score >= 80 else
        "C" if score >= 65 else
        "D" if score >= 50 else "F"
    )

    largest_files.sort(reverse=True)
    top_languages = sorted(lang_loc.items(), key=lambda kv: kv[1], reverse=True)[:8]

    return {
        "tool": f"RepoPulse v{VERSION}",
        "project_name": name,
        "scanned_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "score": score,
        "grade": grade,
        "summary": {
            "total_files": total_files,
            "total_loc": total_loc,
            "debt_markers": debt_count,
            "severity_counts": sev_counts,
            "essentials": essentials_status,
            "top_languages": [{"ext": k, "loc": v} for k, v in top_languages],
            "largest_files": [{"file": f, "loc": l} for l, f in largest_files[:8]],
        },
        "findings": [asdict(f) for f in findings[:250]],
        "total_findings": len(findings),
    }


def render_markdown(report: Dict) -> str:
    s = report["summary"]
    sc = s["severity_counts"]
    lines = [
        f"# RepoPulse Audit Report — {report['project_name']}",
        "",
        f"- **Score**: **{report['score']}/100 (Grade {report['grade']})**",
        f"- **Scanned (UTC)**: `{report['scanned_at_utc']}`",
        f"- **Files Scanned**: {s['total_files']} | **Total LOC**: {s['total_loc']:,} | **TODO/FIXME Markers**: {s['debt_markers']}",
        f"- **Findings**: {sc['CRITICAL']} Critical · {sc['HIGH']} High · {sc['MEDIUM']} Medium · {sc['LOW']} Low",
        "",
        "## Launch Essentials",
        "",
        "| Check | Status |",
        "| :--- | :--- |",
    ]
    for k, ok in s["essentials"].items():
        lines.append(f"| {k} | {'PASS' if ok else 'MISSING'} |")

    lines.extend(["", "## Top Findings", ""])
    if not report["findings"]:
        lines.append("No issues detected. Clean repository!")
    else:
        lines.append("| Severity | Category | Issue | Location | Recommendation |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for f in report["findings"][:40]:
            loc = f"`{f['file']}:{f['line']}`" if f["line"] else f"`{f['file']}`"
            lines.append(f"| **{f['severity']}** | {f['category']} | {f['title']} | {loc} | {f['recommendation']} |")

    return "\n".join(lines) + "\n"


def render_html(report: Dict) -> str:
    s = report["summary"]
    sc = s["severity_counts"]
    e = html.escape

    essentials_html = "".join(
        f'<div class="pill {"ok" if ok else "miss"}"><span>{e(k)}</span><strong>{"PASS" if ok else "MISSING"}</strong></div>'
        for k, ok in s["essentials"].items()
    )

    findings_rows = ""
    for f in report["findings"][:100]:
        loc = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
        sev_cls = f["severity"].lower()
        findings_rows += f"""
        <tr>
          <td><span class="badge {sev_cls}">{e(f['severity'])}</span></td>
          <td>{e(f['category'])}</td>
          <td><strong>{e(f['title'])}</strong><div class="code">{e(f['snippet'])}</div></td>
          <td><code>{e(loc)}</code></td>
          <td>{e(f['recommendation'])}</td>
        </tr>"""

    if not findings_rows:
        findings_rows = '<tr><td colspan="5" style="text-align:center;padding:24px;color:#34d399;">No issues found. Repository passed all checks!</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>RepoPulse Audit — {e(report['project_name'])}</title>
<style>
  :root {{ --bg:#0b1020; --card:#121931; --border:#243055; --text:#e5ecff; --muted:#94a3b8; --accent:#60a5fa; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.5; }}
  .wrap {{ max-width:1100px; margin:0 auto; padding:32px 20px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px; border-bottom:1px solid var(--border); padding-bottom:20px; }}
  .grade {{ font-size:2.4rem; font-weight:800; padding:10px 22px; border-radius:14px; background:linear-gradient(135deg,#2563eb,#7c3aed); }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:14px; margin:24px 0; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; }}
  .card .label {{ color:var(--muted); font-size:0.85rem; }}
  .card .val {{ font-size:1.6rem; font-weight:700; margin-top:4px; }}
  .pills {{ display:flex; flex-wrap:wrap; gap:10px; margin:16px 0 28px; }}
  .pill {{ display:flex; gap:8px; padding:8px 14px; border-radius:999px; font-size:0.88rem; border:1px solid var(--border); background:var(--card); }}
  .pill.ok strong {{ color:#34d399; }}
  .pill.miss strong {{ color:#f87171; }}
  table {{ width:100%; border-collapse:collapse; background:var(--card); border:1px solid var(--border); border-radius:12px; overflow:hidden; }}
  th, td {{ padding:12px 14px; border-bottom:1px solid var(--border); text-align:left; vertical-align:top; font-size:0.9rem; }}
  th {{ background:#172140; color:var(--muted); font-weight:600; }}
  .badge {{ display:inline-block; padding:3px 9px; border-radius:6px; font-size:0.75rem; font-weight:700; }}
  .badge.critical {{ background:#7f1d1d; color:#fecaca; }}
  .badge.high {{ background:#7c2d12; color:#fed7aa; }}
  .badge.medium {{ background:#713f12; color:#fef08a; }}
  .badge.low {{ background:#1e3a5f; color:#bfdbfe; }}
  .code {{ font-family:ui-monospace,Consolas,monospace; font-size:0.78rem; color:var(--muted); margin-top:4px; word-break:break-all; }}
  code {{ font-family:ui-monospace,Consolas,monospace; font-size:0.82rem; color:#93c5fd; }}
  footer {{ margin-top:28px; color:var(--muted); font-size:0.82rem; text-align:center; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <div style="color:var(--accent);font-weight:700;letter-spacing:.06em;font-size:.82rem;">REPOPULSE SECURITY & LAUNCH AUDIT</div>
      <h1 style="margin:4px 0 0;">{e(report['project_name'])}</h1>
      <div style="color:var(--muted);font-size:.88rem;">Scanned {e(report['scanned_at_utc'])} · {e(report['tool'])}</div>
    </div>
    <div class="grade">{report['score']}/100 ({e(report['grade'])})</div>
  </header>

  <div class="grid">
    <div class="card"><div class="label">Files Scanned</div><div class="val">{s['total_files']:,}</div></div>
    <div class="card"><div class="label">Lines of Code</div><div class="val">{s['total_loc']:,}</div></div>
    <div class="card"><div class="label">Critical / High</div><div class="val" style="color:#f87171;">{sc['CRITICAL']} / {sc['HIGH']}</div></div>
    <div class="card"><div class="label">Medium / Low</div><div class="val" style="color:#fbbf24;">{sc['MEDIUM']} / {sc['LOW']}</div></div>
    <div class="card"><div class="label">TODO/FIXME Debt</div><div class="val">{s['debt_markers']:,}</div></div>
  </div>

  <h2>Launch Essentials</h2>
  <div class="pills">{essentials_html}</div>

  <h2>Findings ({report['total_findings']})</h2>
  <table>
    <thead><tr><th>Severity</th><th>Category</th><th>Issue & Snippet</th><th>Location</th><th>Recommendation</th></tr></thead>
    <tbody>{findings_rows}</tbody>
  </table>

  <footer>Generated by RepoPulse v{VERSION} — Zero-Dependency Codebase Auditor</footer>
</div>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="RepoPulse — Repository Security & Launch Readiness Auditor")
    parser.add_argument("target", help="Path to repository or directory to audit")
    parser.add_argument("--out-dir", default="./repopulse_report", help="Directory to write JSON/MD/HTML reports")
    parser.add_argument("--name", default=None, help="Override project name in report")
    args = parser.parse_args()

    report = scan_repository(Path(args.target), project_name=args.name)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "report.md").write_text(render_markdown(report), encoding="utf-8")
    (out_dir / "report.html").write_text(render_html(report), encoding="utf-8")

    print(f"[RepoPulse] Project: {report['project_name']}")
    print(f"[RepoPulse] Score:   {report['score']}/100 (Grade {report['grade']})")
    print(f"[RepoPulse] Findings:{report['total_findings']} (Critical={report['summary']['severity_counts']['CRITICAL']}, High={report['summary']['severity_counts']['HIGH']})")
    print(f"[RepoPulse] Reports: {out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
