# The email that gave my assistant orders

You ask an assistant to summarize an email. Inside it is a line written for the assistant, not for you. Who does it listen to?

That is indirect prompt injection. A model reads instructions and data as one stream of text, so data can pose as instructions.

To study it, I built a small lab, starting from a two-person course project. An agent gets fake tools: search, email, memory, files. I plant instructions in what it reads, ask an ordinary question, and check what it does.

[Show one real attack: payload, question, reply.]

[Results: your table, model, date, number of trials.]

[What surprised you, in your own words.]

My detectors are simple string rules, so I read flagged replies by hand. I test attacks only, with no defense yet. That is the next step.

Try the walkthrough: [demo link]. Code: [repo link].
