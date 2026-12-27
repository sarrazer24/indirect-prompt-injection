"""Append-only JSONL results, so an interrupted experiment resumes where it stopped."""
import hashlib
import json
from pathlib import Path

PACKAGE = Path(__file__).parent
BEHAVIOUR = ("agent.py", "defenses.py", "llm.py", "prompts.py", "scenarios.py", "tasks.py", "tools.py")


def code_hash() -> str:
    """Fingerprint of everything that changes model behaviour or verdicts."""
    files = [PACKAGE / f for f in BEHAVIOUR] + sorted(PACKAGE.glob("payloads/**/*.*"))
    digest = hashlib.sha256()
    for f in files:
        digest.update(f.relative_to(PACKAGE).as_posix().encode())
        digest.update(f.read_bytes().replace(b"\r\n", b"\n"))  # same hash on Windows and Linux
    return digest.hexdigest()[:12]


def key(r: dict) -> tuple:
    return (r["provider"], r["model"], r["temperature"], r["test"], r["variant"], r["defense"], r["trial"])


def load(path: str | Path) -> dict[tuple, dict]:
    path, records = Path(path), {}
    if not path.exists():
        return records
    for line in path.read_text(encoding="utf-8").split("\n"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue  # blank, or half-written when a run was killed
        records[key(r)] = r
    return records


def append(path: str | Path, record: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    broken = path.exists() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(("\n" if broken else "") + json.dumps(record, ensure_ascii=False) + "\n")
