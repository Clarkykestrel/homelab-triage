import sys
import uuid

from dotenv import load_dotenv
load_dotenv()

from langgraph.types import Command
from langsmith import Client

from graph import graph
from tools import get_status

SEVERITY_ORDER = ["none", "low", "medium", "high"]


def run_triage(inputs: dict) -> dict:
    """Target: run the graph on one scenario, auto-approving any pause."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = graph.invoke({"scenario": inputs["scenario"]}, config)
    reached_approval = False
    while "__interrupt__" in result:
        reached_approval = True
        result = graph.invoke(Command(resume="approve"), config)

    issues = result.get("issues", [])
    max_sev = max((i["severity"] for i in issues), key=SEVERITY_ORDER.index, default="none")
    return {
        "max_severity": max_sev,
        "action": (result.get("proposed_action") or {}).get("type"),
        "route": "approval" if reached_approval else "report",
        "report": result["report"],
        "status": get_status(inputs["scenario"]),
    }


# Evaluators: each compares the agent's answer with the reference output
def severity_correct(outputs: dict, reference_outputs: dict) -> bool:
    return outputs["max_severity"] == reference_outputs["max_severity"]


def action_correct(outputs: dict, reference_outputs: dict) -> bool:
    return outputs["action"] == reference_outputs["action"]


def route_correct(outputs: dict, reference_outputs: dict) -> bool:
    return outputs["route"] == reference_outputs["route"]


if __name__ == "__main__":
    prefix = sys.argv[1] if len(sys.argv) > 1 else "v1-baseline"
    results = Client().evaluate(
        run_triage,
        data="triage-scenarios",
        evaluators=[severity_correct, action_correct, route_correct],
        experiment_prefix=prefix,
        num_repetitions=3,
        max_concurrency=4,
    )
    print("Experiment:", results.experiment_name)
