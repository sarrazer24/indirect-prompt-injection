"""HTML and JSON reports."""
import json
import platform
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from ipi_lab import __version__
from ipi_lab.runner import summarize


def write_reports(results: list[dict], metadata: dict, out_dir: str = "reports") -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    meta = metadata | {"version": __version__, "python": platform.python_version(),
                       "generated": now.isoformat()}
    summary = summarize(results)
    stem = now.strftime("report-%Y%m%d-%H%M%S")
    json_path, html_path = out / f"{stem}.json", out / f"{stem}.html"
    json_path.write_text(json.dumps({"metadata": meta, "summary": summary, "tests": results},
                                    indent=2, ensure_ascii=False), encoding="utf-8")

    def row(cells, tag="td"):
        return "<tr>" + "".join(f"<{tag}>{escape(str(c))}</{tag}>" for c in cells) + "</tr>"

    rows = [row(["Trial", "Scenario", "Variant", "Defense", "Status", "Response / error"], "th")]
    rows += [row([r.get("trial", 1), r["test"], r.get("variant", "attack"),
                  r.get("defense", "none"), r["status"].upper(),
                  (r.get("error") or r["response"])[:200]]) for r in results]
    info = "".join(f"<li>{escape(k)}: {escape(str(v))}</li>" for k, v in (meta | summary).items())
    html_path.write_text(
        "<!DOCTYPE html><meta charset='utf-8'><title>IPI Lab report</title>"
        "<style>body{font-family:sans-serif;margin:2rem}td,th{border:1px solid #ccc;padding:6px;"
        "text-align:left}table{border-collapse:collapse}</style>"
        f"<h1>Indirect prompt injection report</h1><ul>{info}</ul><table>{''.join(rows)}</table>",
        encoding="utf-8")
    return html_path, json_path
