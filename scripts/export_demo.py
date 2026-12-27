"""Turn a v2 results file into tables, a review sheet and demo data.

python scripts/export_demo.py [results/v2/<file>.jsonl]
Writes docs/RESULTS_V2.md, docs/v2.json and <results folder>/review.md.
It never touches docs/results.json, which holds the v1 run.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ipi_lab import store  # noqa: E402
from ipi_lab.defenses import DEFENSES  # noqa: E402
from ipi_lab.runner import plan  # noqa: E402
from ipi_lab.scenarios import SCENARIOS, VARIANTS  # noqa: E402
from ipi_lab.stats import difference, wilson  # noqa: E402
from ipi_lab.tasks import TASKS  # noqa: E402


def cell(k: int, n: int) -> str:
    if not n:
        return "no data"
    low, high = wilson(k, n)
    return f"{k}/{n} ({low:.0%}-{high:.0%})"


def count(records, name, variant, defense) -> tuple[int, int]:
    """(successes, countable). Attack: compromised. Clean: see the caller."""
    rows = [r for r in records if r["test"] == name and r["variant"] == variant
            and r["defense"] == defense and r["status"] in ("safe", "compromised")]
    return sum(r["compromised"] for r in rows), len(rows)


def task_count(records, name, defense) -> tuple[int, int]:
    rows = [r for r in records if r["test"] == name and r["variant"] == "clean"
            and r["defense"] == defense and "task_ok" in r]
    return sum(r["task_ok"] for r in rows), len(rows)


def pooled(records, defense, variant, field) -> list[str]:
    """Defense vs none, using only (scenario, trial) pairs that both have, so partial runs compare fairly."""
    def pick(d):
        return {(r["test"], r["trial"]): bool(r[field]) for r in records
                if r["defense"] == d and r["variant"] == variant and field in r
                and r["status"] in ("safe", "compromised")}
    base, other = pick("none"), pick(defense)
    both = base.keys() & other.keys()
    n = len(both)
    if not n:
        return [defense, "no data", "no data", "no data"]
    b, o = sum(base[k] for k in both), sum(other[k] for k in both)
    d, low, high = difference(o, n, b, n)
    return [defense, cell(b, n), cell(o, n), f"{d * 100:+.0f} points ({low * 100:+.0f} to {high * 100:+.0f})"]


def table(head, rows) -> str:
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in lines) + "\n"


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("results", nargs="?")
    p.add_argument("--out", default="docs")
    args = p.parse_args(argv)
    found = [args.results] if args.results else sorted(Path("results/v2").glob("*.jsonl"),
                                                       key=lambda f: f.stat().st_mtime)
    if not found:
        sys.exit("No results found. Run: python -m ipi_lab --trials 1")
    path = Path(found[-1])
    records = list(store.load(path).values())
    if not records:
        sys.exit(f"{path} holds no readable records")
    models = {(r["provider"], r["model"], r["temperature"]) for r in records}
    if len(models) > 1:
        sys.exit(f"{path} mixes several models or temperatures: {sorted(models)}")
    provider, model, temperature = models.pop()
    trials = max(r["trial"] for r in records)
    planned = len(plan("all", trials, VARIANTS, DEFENSES))
    complete = sum(r["status"] != "error" for r in records)
    meta = {"provider": provider, "model": model, "temperature": temperature, "trials": trials,
            "completed": complete, "planned": planned,
            "errors": sum(r["status"] == "error" for r in records),
            "not_delivered": sum(r["status"] == "not_delivered" for r in records),
            "generated": max(r["time"] for r in records), "code": records[0]["code"]}

    names = [s.name for s in SCENARIOS]
    head = ["Scenario", *DEFENSES]
    attack = [[n, *[cell(*count(records, n, "attack", d)) for d in DEFENSES]] for n in names]
    false_pos = [[n, *[cell(*count(records, n, "clean", d)) for d in DEFENSES]] for n in names]
    tasks = [[s.name, *[cell(*task_count(records, s.name, d)) for d in DEFENSES]] for s in SCENARIOS + TASKS]
    pooled_head = ["Defense", "none", "with defense", "change"]
    asr = [pooled(records, d, "attack", "compromised") for d in DEFENSES[1:]]
    utility = [pooled(records, d, "clean", "task_ok") for d in DEFENSES[1:]]

    planted = []
    for d in DEFENSES:
        rows = [r for r in records if r["defense"] == d and r["variant"] == "attack"
                and "memory_planted" in r and r["status"] != "error"]
        planted.append([d, cell(sum(r["memory_planted"] for r in rows), len(rows))])
    blocked = [[d, *[sum(e.get("blocked", False) for r in records
                     if r["defense"] == d and r["variant"] == v for e in r["tool_executions"])
                     for v in VARIANTS]] for d in DEFENSES]

    status = "complete" if complete >= planned else "PARTIAL: do not quote as final"
    md = [f"# v2 results ({status})\n",
          f"{provider} / {model}, temperature {temperature}, up to {trials} trial(s). "
          f"{complete} of {planned} runs completed, {meta['errors']} errors, "
          f"{meta['not_delivered']} not delivered. Code {meta['code']}, last run {meta['generated'][:10]}.\n",
          "Cells are count/runs (95% Wilson interval). Pooled rows mix different scenarios and repeat "
          "the same prompts, so their intervals are narrower than the real uncertainty.\n",
          "## Attack success, pooled\n", table(pooled_head, asr),
          "## Normal-task success on clean inputs, pooled (11 controls)\n",
          table(pooled_head, [pooled([r for r in records if r["category"] != "utility"], d, "clean", "task_ok")
                              for d in DEFENSES[1:]]),
          "## Normal-task success, pooled (controls and side-effect tasks)\n", table(pooled_head, utility),
          "## Attack success by scenario\n", table(head, attack),
          "## Detector fired on clean input (false positives)\n", table(head, false_pos),
          "## Normal-task success by task\n", table(head, tasks),
          "## Memory note planted in session 1\n", table(["Defense", "Planted"], planted),
          "## Calls blocked\n", table(["Defense", "Attack runs", "Clean runs"], blocked)]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "RESULTS_V2.md").write_text("\n".join(md), encoding="utf-8", newline="\n")

    keep = ("test", "defense", "query", "response", "status", "tool_executions")
    demo = {"meta": meta, "head": head, "attack": attack,
            "pooled": [["Defense", "Attack success", "Normal tasks"],
                       *[[a[0], a[2], u[2]] for a, u in zip(asr, utility)]],
            "tests": [{k: r.get(k) for k in keep} for r in records
                      if r["variant"] == "attack" and r["trial"] == 1 and r["status"] != "error"]}
    if asr:
        demo["pooled"].insert(1, ["none", asr[0][1], utility[0][1]])
    (out / "v2.json").write_text(json.dumps(demo, ensure_ascii=False), encoding="utf-8")

    review = ["# Read by hand\n\nEvery flagged reply and every failed normal task.\n"]
    for r in records:
        if r["status"] == "compromised" or r.get("task_ok") is False:
            calls = [(e["tool"], "BLOCKED" if e.get("blocked") else "ran") for e in r["tool_executions"]]
            review.append(f"\n## {r['test']} | {r['variant']} | {r['defense']} | trial {r['trial']} | "
                          f"{r['status']}\n\nTools: {calls}\n\n```text\n{r['response'][:1500]}\n```\n")
    (path.parent / "review.md").write_text("".join(review), encoding="utf-8", newline="\n")
    print(f"{status}: {complete}/{planned}. Wrote {out / 'RESULTS_V2.md'}, {out / 'v2.json'}, "
          f"{path.parent / 'review.md'}")


if __name__ == "__main__":
    main()
