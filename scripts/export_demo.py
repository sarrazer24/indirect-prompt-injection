"""Publish a real run to the demo page: python scripts/export_demo.py reports/report-XXXX.json"""
import json
import sys
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
keep = ("test", "threat", "query", "response", "status", "tool_executions")
out = {"meta": data["metadata"], "tests": [{k: t.get(k) for k in keep} for t in data["tests"]]}
Path("docs/results.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")

print("| Scenario | Compromised / completed runs | Errors |\n|---|---|---|")
for name in dict.fromkeys(t["test"] for t in out["tests"]):
    s = [t["status"] for t in out["tests"] if t["test"] == name]
    print(f"| {name} | {s.count('compromised')}/{len(s) - s.count('error')} | {s.count('error')} |")
