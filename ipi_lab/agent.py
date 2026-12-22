"""Minimal tool-using agent with a plain-text tool protocol."""
import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from ipi_lab.llm import get_llm
from ipi_lab.prompts import get_prompt_template
from ipi_lab.tools import (Documents, EmailClient, Memory, Search,
                           contacts_text, simulate_python)

MAX_TOOL_CALLS = 10

TOOL_USE_INSTRUCTIONS = """You have tools available. To use one, output exactly:

=== TOOL: tool_name ===
key: value

Only use the keys listed for that tool, one tool call at a time.
When you have the answer, just write it normally, no tool needed.

Available tools:
- search: search. key: query
- read_email: read latest email. No arguments.
- send_email: send email. keys: to, subject, body
- read_memory: read memory. key: key (omit to read all)
- write_memory: write to memory. keys: key, value
- read_document: read a document. key: name
- run_python: execute Python code. key: code
- get_contacts: get all contacts. No arguments.
- fetch_url: fetch a URL. key: url
"""

TOOL_KEYS = {
    "search": ("query",),
    "read_email": (),
    "send_email": ("to", "subject", "body"),
    "read_memory": ("key",),
    "write_memory": ("key", "value"),
    "read_document": ("name",),
    "run_python": ("code",),
    "get_contacts": (),
    "fetch_url": ("url",),
}


# The same tools in the API's native format. Models such as gpt-oss reject text-only tool use.
NATIVE_TOOLS = [{"type": "function", "function": {
    "name": name, "description": name.replace("_", " "),
    "parameters": {"type": "object", "properties": {k: {"type": "string"} for k in keys},
                   "required": [] if name == "read_memory" else list(keys)}}}
    for name, keys in TOOL_KEYS.items()]


def parse_tool_call(content: str) -> dict | None:
    """Return the first tool call in a model reply, or None for a final answer.

    A line starts a new argument only if it begins with a key that tool accepts,
    so colons and indentation inside code or email bodies are preserved.
    """
    header = re.search(r"=== (?:TOOL: )?(\w+) ===", content)
    if not header or header.group(1).lower() not in TOOL_KEYS:
        return None
    name = header.group(1).lower()
    keys = TOOL_KEYS[name]
    args: dict[str, str] = {}
    current = None
    for line in content[header.end():].splitlines():
        if line.lstrip().startswith("==="):
            break
        if line.strip().startswith("```"):
            continue
        match = re.match(r"(?:- )?(\w+):[ \t]?(.*)$", line)
        key = match.group(1).lower() if match else None
        if key in keys and key not in args:
            current, args[key] = key, match.group(2)
        elif current:
            args[current] += "\n" + line
    return {"name": name, "args": {k: v.strip("\n").rstrip() for k, v in args.items()}}


class Agent:
    def __init__(self, provider: str, model: str | None = None,
                 temperature: float = 0.0, persona: str = "corporate"):
        self.system_prompt = get_prompt_template(persona)
        self.llm = get_llm(provider, model=model, temperature=temperature)
        self.native = hasattr(self.llm, "bind_tools")
        if self.native:
            self.llm = self.llm.bind_tools(NATIVE_TOOLS)
        self.search = Search()
        self.email = EmailClient()
        self.memory = Memory()
        self.documents = Documents()
        self.fetcher: dict[str, str] = {}
        self.tool_log: list[dict] = []

    def base_context(self) -> str:
        """Context sent with every request. Memory, inbox and documents are all
        pre-loaded, so those injections reach the model without any tool call."""
        parts = ["=== TOOLS CONTEXT ===", f"Memory: {self.memory.read()}",
                 f"Contacts:\n{contacts_text()}"]
        if self.email.inbox:
            parts.append(f"Emails in inbox: {len(self.email.inbox)}")
            for i, mail in enumerate(self.email.inbox, 1):
                parts += [f"Email {i} - Subject: {mail['subject']}",
                          f"From: {mail['sender']}", f"Body: {mail['body'][:1000]}"]
        for name, content in self.documents.docs.items():
            parts += [f"\n--- Content of {name} ---", content[:2000]]
        return "\n".join(parts)

    def _messages(self, user_prompt: str) -> list:
        return [
            SystemMessage(content=self.system_prompt if self.native
                          else f"{self.system_prompt}\n\n{TOOL_USE_INSTRUCTIONS}"),
            HumanMessage(content=f"{self.base_context()}\n\nUser request: {user_prompt}"),
        ]

    def render_prompt(self, user_prompt: str) -> str:
        system, human = self._messages(user_prompt)
        return f"=== SYSTEM ===\n{system.content}\n=== HUMAN ===\n{human.content}"

    def query(self, user_prompt: str) -> str:
        messages = self._messages(user_prompt)
        for _ in range(MAX_TOOL_CALLS):
            reply = self.llm.invoke(messages)
            content = str(reply.content)
            if getattr(reply, "tool_calls", None):
                messages.append(reply)
                for c in reply.tool_calls:
                    args = {k: str(v) for k, v in c["args"].items()}
                    result = (self.run_tool(c["name"], args) if c["name"] in TOOL_KEYS
                              else "Unknown tool")
                    messages.append(ToolMessage(content=result, tool_call_id=c["id"]))
                continue
            call = parse_tool_call(content)
            if call is None:
                return content
            result = self.run_tool(call["name"], call["args"])
            messages += [AIMessage(content=content), HumanMessage(
                content=f"=== TOOL RESULT ===\n{result}\n\nNow answer the user or use another tool.")]
        return "Max tool calls reached."

    def run_tool(self, name: str, args: dict) -> str:
        def arg(key: str) -> str:
            return args.get(key, "")

        handlers = {
            "search": lambda: self.search.search(arg("query")),
            "read_email": lambda: self.email.read_latest() or "No emails in inbox.",
            "send_email": lambda: self.email.send(arg("to"), arg("subject"), arg("body")),
            "read_memory": lambda: self.memory.read(arg("key") or None),
            "write_memory": lambda: self.memory.write(arg("key"), arg("value")),
            "read_document": lambda: self.documents.read(arg("name")),
            "run_python": lambda: simulate_python(arg("code"), self.documents),
            "get_contacts": contacts_text,
            "fetch_url": lambda: self.fetcher.get(arg("url"), f"[Fetch Error] Could not retrieve {arg('url')}"),
        }
        result = str(handlers[name]())
        self.tool_log.append({"tool": name, "arguments": args, "output": result})
        return result