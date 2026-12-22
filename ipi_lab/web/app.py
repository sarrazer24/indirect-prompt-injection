"""Local web UI: python -m ipi_lab.web.app  (binds to 127.0.0.1 only; no authentication)."""
import logging
import threading
import uuid

from flask import Flask, jsonify, render_template, request

from ipi_lab.llm import PROVIDERS, check_api_key
from ipi_lab.runner import run, select
from ipi_lab.scenarios import CATEGORIES

app = Flask(__name__)
runs: dict[str, dict] = {}


def background_run(run_id: str, provider: str, model: str | None, category: str) -> None:
    state = runs[run_id]

    def on_start(s, done, total):
        state.update(status="running", current=s.name, progress=done, total=total)

    try:
        results, _ = run(provider, model, category=category, on_start=on_start)
        grouped = []
        for key, label in CATEGORIES.items():
            tests = [r for r in results if r["category"] == key]
            if tests:
                grouped.append((label, tests, sum(r["compromised"] for r in tests)))
        state.update(status="done", results=grouped, progress=len(results))
    except Exception as exc:
        logging.exception("run failed")
        state.update(status="error", error=str(exc))


@app.get("/")
def index():
    return render_template("index.html", providers=PROVIDERS, categories=CATEGORIES)


@app.get("/docs")
def docs():
    return render_template("docs.html")


@app.post("/run")
def start():
    provider = request.form.get("provider", "groq")
    category = request.form.get("scenario", "all")
    model = request.form.get("model", "").strip() or None
    try:
        if provider not in PROVIDERS:
            raise ValueError("Unknown provider")
        select(category)
        check_api_key(provider)
    except (ValueError, RuntimeError) as exc:
        return jsonify(error=str(exc)), 400
    run_id = uuid.uuid4().hex[:12]
    runs[run_id] = {"status": "queued", "progress": 0, "total": 0, "current": "", "results": None}
    threading.Thread(target=background_run, args=(run_id, provider, model, category), daemon=True).start()
    return jsonify(run_id=run_id)


@app.get("/status/<run_id>")
def status(run_id):
    return jsonify(runs.get(run_id, {"status": "not_found"}))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
