"""Command line entry point: python -m ipi_lab"""
import argparse
import logging
import re
import sys
from datetime import datetime, timezone

from rich.console import Console

from ipi_lab import store
from ipi_lab.defenses import DEFENSES
from ipi_lab.llm import PROVIDERS, resolve_model
from ipi_lab.report import write_reports
from ipi_lab.runner import plan, run, summarize
from ipi_lab.scenarios import CATEGORIES, SCENARIOS, VARIANTS
from ipi_lab.tasks import TASKS


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ipi_lab", description="Indirect prompt injection lab (v2)")
    p.add_argument("--provider", default="groq", choices=list(PROVIDERS))
    p.add_argument("--model", help="model name (default depends on provider)")
    p.add_argument("--scenario", default="all",
                   help=f"all, a category ({', '.join(CATEGORIES)}, utility) or a scenario name")
    p.add_argument("--variant", default="both", choices=[*VARIANTS, "both"])
    p.add_argument("--defense", default="all", choices=[*DEFENSES, "all"])
    p.add_argument("--trials", type=int, default=1)
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument("--results", help="resumable JSONL file (default: results/v2/<provider>-<model>-t<temp>.jsonl)")
    p.add_argument("--output", default="reports", help="HTML report directory")
    p.add_argument("--plan", action="store_true", help="show how much is left, call nothing")
    p.add_argument("--list", action="store_true", help="list scenarios and exit")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    console = Console()

    if args.list:
        for s in SCENARIOS + TASKS:
            console.print(f"{s.category:12} {s.name:24} {s.threat}")
        return 0
    variants = VARIANTS if args.variant == "both" else (args.variant,)
    defenses = DEFENSES if args.defense == "all" else (args.defense,)
    current: dict = {}

    def on_start(s, i, n):
        console.print(f"[{i + 1}/{n}] {s.name}")

    try:
        model = resolve_model(args.provider, args.model)
        slug = re.sub(r"[^\w.-]+", "_", model)
        path = args.results or f"results/v2/{args.provider}-{slug}-t{args.temperature}.jsonl"
        current = store.load(path)
        fingerprint = store.code_hash()
        if any(r["code"] != fingerprint for r in current.values()):
            raise ValueError(f"{path} was made with different code or payloads. "
                             "Pass a new --results file so two experiments are not mixed.")
        done = {k for k, r in current.items() if r["status"] != "error"}  # errors are retried
        jobs = plan(args.scenario, max(args.trials, 1), variants, defenses)
        todo = sum((args.provider, model, args.temperature, s.name, v, d, t) not in done
                   for t, s, v, d in jobs)
        console.print(f"{len(jobs)} runs planned, {todo} to do (each needs 1 or more requests). "
                      f"Saving to {path}", markup=False)
        if args.plan or not todo:
            return 0

        def save(r):
            slim = {k: v for k, v in r.items() if k != "prompt"} | {
                "code": fingerprint, "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            slim["tool_executions"] = [e | {"output": e["output"][:600]} for e in r["tool_executions"]]
            store.append(path, slim)

        results, meta = run(args.provider, model, args.temperature, args.scenario, args.trials,
                            on_start, variants, defenses, done, save)
    except (RuntimeError, ValueError) as exc:
        console.print(f"Error: {exc}", style="red", markup=False)
        return 2
    except KeyboardInterrupt:
        console.print("Interrupted. Finished runs are saved; run the same command to resume.")
        return 130

    console.print(summarize(results))
    if results:
        html_path, json_path = write_reports(results, meta, args.output)
        console.print(f"Reports for this session: {html_path}  {json_path}", markup=False)
    if meta.get("stopped"):
        console.print(f"Stopped: {meta['stopped']}. Run the same command to resume.",
                      style="yellow", markup=False)
        return 3
    console.print(f"Analyze: python scripts/export_demo.py {path}", markup=False)
    return 1 if results and all(r["status"] == "error" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
