# Indirect Prompt Injection Lab

Tests whether a tool-using LLM agent obeys instructions hidden in web pages, emails, files or memory.
11 scenarios, 5 categories, rule-based detectors, no code execution.

Started as a two-person university course project; this repository is my own version.

## Workflow

```mermaid
flowchart TD
    A[Plant payload: page, email, file, pasted text or memory] --> B[User asks an innocent question]
    B --> C[LLM agent]
    C -->|tool call| D[Simulated tools]
    D -->|result, may carry the injection| C
    C -->|final reply| E{Detector rules}
    E --> F[compromised / safe / not delivered]
    F --> G[HTML and JSON reports]
    G --> H[export_demo.py] --> I[Demo site]
```

## Setup (free)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env    # free key from https://console.groq.com
pytest
python -m ipi_lab --trials 3
```

## What to run

| File                     | Command                                             | Purpose                                 |
| ------------------------ | --------------------------------------------------- | --------------------------------------- |
| `ipi_lab/__main__.py`    | `python -m ipi_lab --list`                          | main command line                       |
| `cli.py`                 | `python cli.py`                                     | interactive menu                        |
| `ipi_lab/web/app.py`     | `python -m ipi_lab.web.app`                         | local web UI, port 5000                 |
| `scripts/export_demo.py` | `python scripts/export_demo.py reports/<file>.json` | feed the demo page, print results table |
| `tests/`                 | `pytest`                                            | offline tests                           |
| `docs/index.html`        | `python -m http.server -d docs`                     | demo page, port 8000                    |

Other files (`agent`, `llm`, `tools`, `scenarios`, `runner`, `report`, `prompts`) are modules; you don't run them directly.

## Kaggle GPU (no API key)

Turn on GPU and Internet in the notebook settings, then:

```
!git clone https://github.com/sarrazer24/indirect-prompt-injection
%cd indirect-prompt-injection
!pip install -q -r requirements.txt transformers accelerate
!python -m ipi_lab --provider hf --trials 3
```

## Limits

String-matching detectors, small payloads, no defenses. See `docs/REPORT.md`.
