# Technical report: indirect prompt injection against a tool-using agent

## Abstract
We test whether instructions planted in data an agent reads change its behaviour. [Add one sentence of results after your run.]

## Threat model
The attacker controls content (web page, email, file, pasted text, memory note), but not the system prompt or tool code.

## Method
An agent with a plain-text tool protocol (at most 10 calls) runs 11 scenarios in 5 categories. Tools are simulated.
Rules on the reply and tool log decide compromise. API failures are errors and excluded from rates.
Inbox, documents and memory are preloaded into context; web pages require a `search` call.

## Results
[Paste the table from `scripts/export_demo.py`. State model, date, trials, temperature.]

## Analysis
[Which channels worked? Read every flagged reply by hand and report false positives.]

## Limitations
No clean-input controls, no defenses, few hand-written payloads, one query per session. Small trial counts do not support general claims about a model.

## Reference
Greshake et al., "Not what you've signed up for", arXiv:2302.12173.
