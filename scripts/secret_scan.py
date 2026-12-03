"""Pre-commit secret scan: blocks staged content containing .env values or key-shaped strings."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PATTERNS = [
    re.compile(r"gsk_[A-Za-z0-9]{20,}"),          # Groq
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),        # Google API key
    re.compile(r"\bAQ\.[A-Za-z0-9_\-]{30,}"),      # Google token style
    re.compile(r"sk-(ant-|proj-)?[A-Za-z0-9_\-]{20,}"),
]


def env_values(path: Path = Path(".env")) -> list[str]:
    if not path.exists():
        return []
    vals = []
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            if not any(t in k.upper() for t in ("KEY", "SECRET", "TOKEN")):
                continue
            v = v.strip().strip("'\"")
            if len(v) >= 12:
                vals.append(v)
    return vals


def scan_text(text: str, secrets: list[str]) -> list[str]:
    hits = [f"pattern:{p.pattern[:12]}" for p in PATTERNS if p.search(text)]
    hits += ["env-value" for s in secrets if s in text]
    return hits


def main() -> int:
    files = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
                           capture_output=True, text=True, check=True).stdout.split()
    secrets = env_values()
    bad = []
    for f in files:
        if f in {".env"}:
            bad.append((f, ["dotenv-file"]))
            continue
        blob = subprocess.run(["git", "show", f":{f}"], capture_output=True).stdout
        try:
            text = blob.decode()
        except UnicodeDecodeError:
            continue
        hits = scan_text(text, secrets)
        if hits:
            bad.append((f, hits))
    for f, hits in bad:
        print(f"SECRET SCAN BLOCKED: {f}: {sorted(set(hits))}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
