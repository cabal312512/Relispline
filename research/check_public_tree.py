"""Check the Git index before publication; never traverse private workspaces.

This is a practical disclosure guard, not a complete secret-detection service.
Only tracked/indexed files are eligible for a public source release.
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOCKED_NAMES = {"closeout_report.md", "claim_evidence_map.md", "theory_rigidity.md", "theory_recheck.md", "decisions.md", "task.md"}
BLOCKED_PARTS = {".venv", ".cache", ".tools", ".publication", "__pycache__", "paper", "browser-profile", "evidence", "dist", "build"}
BLOCKED_SUFFIXES = {".pdf", ".tex", ".bib", ".bst", ".cls", ".aux", ".prof", ".pem", ".key"}
PATTERNS = [
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("GitHub credential", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})\b")),
    ("cloud credential", re.compile(r"\bAKIA[A-Z0-9]{16}\b")),
    ("credential-bearing URL", re.compile(r"https?://[^\s/:@]+:[^\s/@]+@")),
    ("private local path", re.compile(r"(?:[A-Za-z]:[\\/]Users[\\/]|E:[\\/]CrossGuard[\\/]|/(?:Users|home)/[^/\s]+/)", re.I)),
]


def main():
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    paths = [p for p in raw.decode("utf-8").split("\0") if p]
    problems = []
    for name in paths:
        path = Path(name)
        if (path.name.lower() in BLOCKED_NAMES or path.name.lower().startswith(('closeout_report','claim_evidence_map','theory_rigidity','theory_recheck')) or path.suffix.lower() in BLOCKED_SUFFIXES
                or any(p.lower() in BLOCKED_PARTS or p.lower().startswith("dcc_") for p in path.parts)
                or path.name.lower().startswith(".env") or "prompt" in path.name.lower()):
            problems.append({"path": name, "reason": "outside public scope"})
        data = (ROOT / path).read_bytes()
        try:
            content = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            continue
        for label, pattern in PATTERNS:
            if pattern.search(content):
                problems.append({"path": name, "reason": label})
        if path.suffix.lower() == ".md":
            for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", content):
                target = target.split("#", 1)[0].strip().strip("<>")
                if not target or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                    continue
                if not (ROOT / path.parent / target).exists():
                    problems.append({"path": name, "reason": "missing relative link", "target": target})
    print(json.dumps({"passed": not problems, "tracked_files": len(paths), "problems": problems}, indent=2))
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
