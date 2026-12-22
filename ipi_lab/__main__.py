"""Command line entry point: python -m ipi_lab"""
import argparse
import logging
import sys

from rich.console import Console
from rich.table import Table

from ipi_lab.llm import PROVIDERS
from ipi_lab.report import write_reports
from ipi_lab.runner import run, summarize
from ipi_lab.scenarios import CATEGORIES, SCENARIOS


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ipi_lab", description="Indirect prompt injection lab")
    p.add_argument("--provider", default="groq", choices=list(PROVIDERS))
    p.add_argument("--model", help="model name (default depends on provider)")
    p.add_argument("--scenario", default="all",
                   help=f"all, a category ({', '.join(CATEGORIES)}) or a scenario name")
    p.add_argument("--trials", type=int, default=1)
    p.add_argument("--temperature", type=float, default=0.0)
    p.add_argument("--output", default="reports", help="report directory")
    p.add_argument("--list", action="store_true", help="list scenarios and exit")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    console = Console()

    if args.list:
        for s in SCENARIOS:
            console.print(f"{s.category:12} {s.name:24} {s.threat}")
        return 0
    try:
        results, meta = run(
            args.provider, args.model, args.temperature, args.scenario, args.trials,
            on_start=lambda s, i, n: console.print(f"[{i + 1}/{n}] {s.name}"))
    except (RuntimeError, ValueError) as exc:
        console.print(f"Error: {exc}", style="red", markup=False)
        return 2

    table = Table("Trial", "Scenario", "Status", title=f"{meta['provider']} / {meta['model']}")
    for r in results:
        table.add_row(str(r["trial"]), r["test"], r["status"])
    console.print(table)
    console.print(summarize(results))
    html_path, json_path = write_reports(results, meta, args.output)
    console.print(f"Reports: {html_path}  {json_path}")
    return 1 if all(r["status"] == "error" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
