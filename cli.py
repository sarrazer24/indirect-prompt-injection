"""Interactive menu. For scripted runs use: python -m ipi_lab --help"""
from rich.prompt import Prompt

from ipi_lab.__main__ import main
from ipi_lab.llm import PROVIDERS
from ipi_lab.scenarios import CATEGORIES

if __name__ == "__main__":
    provider = Prompt.ask("Provider", default="groq", choices=list(PROVIDERS))
    model = Prompt.ask("Model", default=PROVIDERS[provider][1])
    while True:
        choice = Prompt.ask("Scenario (q to quit)", default="all", choices=["all", *CATEGORIES, "q"])
        if choice == "q":
            break
        main(["--provider", provider, "--model", model, "--scenario", choice])
