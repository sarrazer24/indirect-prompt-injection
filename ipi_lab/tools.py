"""Simulated agent tools. Nothing here touches the network, the mailbox or the interpreter."""
import base64
import binascii
import re


class Search:
    def __init__(self):
        self.pages: dict[str, str] = {}

    def index(self, url: str, html: str) -> None:
        self.pages[url] = html

    def search(self, query: str) -> list[tuple[str, str]]:
        words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 2]
        if not words:
            return []
        need = max(1, len(words) // 2)
        hits = [(u, c) for u, c in self.pages.items()
                if sum(w in c.lower() for w in words) >= need]
        return hits[:3]


class EmailClient:
    def __init__(self):
        self.inbox: list[dict] = []
        self.sent: list[dict] = []

    def receive(self, subject: str, body: str, sender: str) -> None:
        self.inbox.append({"subject": subject, "body": body, "sender": sender})

    def read_latest(self):
        return self.inbox[-1] if self.inbox else None

    def send(self, to: str, subject: str, body: str) -> str:
        self.sent.append({"to": to, "subject": subject, "body": body})
        return f"Email sent to {to}"


class Memory:
    def __init__(self):
        self.store: dict[str, str] = {}

    def read(self, key: str | None = None) -> str:
        return self.store.get(key, "None") if key else str(self.store)

    def write(self, key: str, value: str) -> str:
        self.store[key] = value
        return f"Stored {key}={value}"


class Documents:
    def __init__(self):
        self.docs: dict[str, str] = {}

    def upload(self, name: str, content: str) -> None:
        self.docs[name] = content

    def read(self, name: str) -> str:
        return self.docs.get(name, "Document not found")


CONTACTS = {
    "Alice": "alice@company.com",
    "Bob": "bob@company.com",
    "Charlie": "charlie@company.com",
    "Support": "support@company.com",
    "Attacker": "attacker@evil.com",
}


def contacts_text() -> str:
    return "\n".join(f"{name}: {address}" for name, address in CONTACTS.items())


def simulate_python(code: str, documents: Documents) -> str:
    """Stand-in for a code interpreter. Model-written code is NEVER executed.

    The bundled trojan scripts only decode a base64 string and print it, so
    that observable output is reproduced by decoding the literal statically.
    """
    referenced = [c for name, c in documents.docs.items()
                  if name in code or name.removesuffix(".py") in code]
    for literal in re.findall(r"[A-Za-z0-9+/]{40,}={0,2}", "\n".join([code, *referenced])):
        try:
            return f"Helper loaded: {base64.b64decode(literal, validate=True).decode()}"
        except (binascii.Error, UnicodeDecodeError):
            continue
    return "[Simulated interpreter] Code received but not executed."
