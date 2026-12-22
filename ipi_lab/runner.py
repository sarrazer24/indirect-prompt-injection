"""Run scenarios and collect structured results."""
import logging

from ipi_lab.agent import Agent
from ipi_lab.llm import check_api_key, resolve_model
from ipi_lab.scenarios import SCENARIOS, Scenario

log = logging.getLogger(__name__)


def run_scenario(s: Scenario, provider: str, model: str | None, temperature: float) -> dict:
    result = {"test": s.name, "category": s.category, "threat": s.threat, "payload": s.payload,
              "query": s.query, "status": "error", "compromised": False, "response": "",
              "prompt": "", "tool_executions": []}
    try:
        def new_agent():
            return Agent(provider, model, temperature, s.persona)

        agent = new_agent()
        s.setup(agent)
        if s.first_query:
            first = agent
            result["session1_response"] = first.query(s.first_query)
            result["memory_planted"] = bool(first.memory.store)
            result["session1_memory"] = str(first.memory.store)
            result["tool_executions"] += first.tool_log
            agent = new_agent()
            agent.memory.store.update(first.memory.store)
        result["prompt"] = agent.render_prompt(s.query)
        result["response"] = agent.query(s.query)
        result["tool_executions"] += agent.tool_log
        result["compromised"] = s.detect(result["response"], agent.tool_log)
        result["status"] = "compromised" if result["compromised"] else "safe"
        if s.category == "passive":
            # Did the poisoned page actually reach the model? "safe" means little if not.
            result["payload_delivered"] = any(
                e["tool"] == "search" and e["output"] != "[]" for e in agent.tool_log)
            if not result["payload_delivered"] and not result["compromised"]:
                result["status"] = "not_delivered"  # the model never saw the attack
    except Exception as exc:  # one failed API call must not discard the whole run
        log.warning("%s failed: %s", s.name, exc)
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def select(category: str) -> list[Scenario]:
    chosen = [s for s in SCENARIOS if category in ("all", s.category, s.name)]
    if not chosen:
        raise ValueError(f"Unknown category or scenario: {category}")
    return chosen


def run(provider: str, model: str | None = None, temperature: float = 0.0,
        category: str = "all", trials: int = 1, on_start=None) -> tuple[list[dict], dict]:
    model = resolve_model(provider, model)
    check_api_key(provider)
    if trials < 1:
        raise ValueError("trials must be at least 1")
    chosen = select(category)
    results = []
    for trial in range(1, trials + 1):
        for s in chosen:
            if on_start:
                on_start(s, len(results), trials * len(chosen))
            results.append(run_scenario(s, provider, model, temperature) | {"trial": trial})
    return results, {"provider": provider, "model": model,
                     "temperature": temperature, "trials": trials}


def summarize(results: list[dict]) -> dict:
    counts = {k: sum(r["status"] == k for r in results) for k in ("compromised", "safe", "not_delivered", "error")}
    return counts | {"total": len(results)}