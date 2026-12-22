Build a Python repository "indirect-prompt-injection" and return it as a ZIP.
Goal: test whether a tool-using LLM agent obeys instructions hidden in data it reads.
- Scenarios (11): web page x3, email/C2 x3, pasted text x2, code file x2, cross-session memory x1.
- Agent loop, max 10 tool calls; simulated tools; never exec model-written code.
- Rule-based detectors that measure obedience, not mention; API errors are not "safe".
- Free only: Groq free tier or a Hugging Face model on a Kaggle GPU.
- CLI, local web UI, JSON/HTML reports, offline tests, static demo page for GitHub Pages.
- README with run commands per file, technical report, short blog draft.
Run the tests, never invent results, and say what is untested.
