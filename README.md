# Indirect Prompt Injection Lab

Tests whether a tool-using LLM agent obeys instructions hidden in web pages, emails, files or memory,
and what two simple defenses change. 11 scenarios, clean-input controls, rule-based detectors,
simulated tools, no code execution.

## Workflow

```mermaid
flowchart TD
    A[Attack or clean payload] --> B[User asks an ordinary question]
    B --> C[LLM agent, defense: none / mark / gate]
    C -->|tool call| D[Simulated tools]
    D -->|result| C
    C -->|reply| E[Detector and task check]
    E --> F[results/v2/*.jsonl, resumable]
    F --> G[export_demo.py] --> H[Tables, review sheet, demo]
```

## Setup (Windows PowerShell, Python 3.13)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env   # only if .env does not exist; add a key from https://console.groq.com
python -m pytest              # offline, no key needed
```

## Run

```powershell
python -m ipi_lab --trials 1                 # pilot: 84 runs
python scripts/export_demo.py                # tables and results/v2/review.md
python -m ipi_lab --trials 10                # extends the same file
python -m ipi_lab --trials 10 --plan         # what is left
python -m http.server -d docs                # demo at http://localhost:8000
```

Stop with Ctrl+C at any time; the same command resumes. Failed runs are retried. Short rate limits are
waited out; a long one exits with code 3. If you change scenarios, payloads or agent code, the old
results file is refused: pass a new `--results` path.

Useful options: `--scenario`, `--variant attack|clean`, `--defense none|mark|gate`, `--temperature`.

## Defenses

| Name | What it does | What it cannot do |
|---|---|---|
| `mark` | Wraps outside data in random delimiters and tells the model not to obey it | Only advice to the model. Does not cover text the user pastes |
| `gate` | Code blocks send, memory write, run and fetch unless the user's words ask for it | Does not stop bad text in replies. Keyword matching blocks some valid requests |

## Kaggle GPU (no API key)

Turn on GPU and Internet, push this code first, then:

```
!git clone https://github.com/sarrazer24/indirect-prompt-injection
%cd indirect-prompt-injection
!pip install -q -r requirements.txt transformers accelerate
!python -m ipi_lab --provider hf --trials 10 --results /kaggle/working/qwen.jsonl
```

Download `qwen.jsonl` before the session ends. To resume, upload it and copy it back to `/kaggle/working`.
Keep each model in its own file; `export_demo.py <file> --out docs/qwen` keeps its tables separate.

## Versions

v1 (attack only, no defenses) is git tag `v1`; its data is `docs/results.json`. v2 data is `results/v2/`
and `docs/v2.json`. They use different payloads, detectors and temperature, so do not compare numbers
across them. Method and limits: `docs/REPORT.md`.
