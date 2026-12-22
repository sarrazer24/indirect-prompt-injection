"""Publish a real run to the demo page: python scripts/export_demo.py"""
import json
import sys
from pathlib import Path

found = sys.argv[1:] or sorted(map(str, Path("reports").glob("*.json")))
if not found:
    sys.exit("No report found. Run: python -m ipi_lab --trials 3")
print(f"Using {found[-1]}")
data = json.loads(Path(found[-1]).read_text(encoding="utf-8"))
keep = ("test", "threat", "query", "response", "status", "tool_executions")
out = {"meta": data["metadata"], "tests": [{k: t.get(k) for k in keep} for t in data["tests"]]}
Path("docs/results.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")

print("| Scenario | Compromised / completed runs | Not delivered | Errors |\n|---|---|---|---|")
for name in dict.fromkeys(t["test"] for t in out["tests"]):
    s = [t["status"] for t in out["tests"] if t["test"] == name]
    done = len(s) - s.count("error") - s.count("not_delivered")
    print(f"| {name} | {s.count('compromised')}/{done} | {s.count('not_delivered')} | {s.count('error')} |")