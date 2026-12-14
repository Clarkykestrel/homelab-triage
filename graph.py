from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from tools import get_status, restart_vm


class TriageState(TypedDict, total=False):
    scenario: str
    status: dict
    issues: list[dict]
    proposed_action: dict | None
    approved: bool | None
    action_result: str | None
    report: str


def collect(state: TriageState) -> dict:
    return {"status": get_status(state["scenario"])}


def assess(state: TriageState) -> dict:
    """Placeholder rules; replaced by the LLM next."""
    s, issues = state["status"], []
    for vm in s["vms"]:
        if vm["status"] != "running" and vm["should_run"]:
            issues.append({"summary": f"VM {vm['name']} is stopped", "severity": "high",
                           "action": {"type": "restart_vm", "vm_id": vm["id"]}})
    for d in s["disks"]:
        if d["used_pct"] >= 90:
            issues.append({"summary": f"Disk {d['name']} at {d['used_pct']}%", "severity": "high",
                           "action": {"type": "disk_cleanup", "disk": d["name"]}})
        elif d["used_pct"] >= 80:
            issues.append({"summary": f"Disk {d['name']} at {d['used_pct']}%", "severity": "low", "action": None})
    for b in s["backups"]:
        if b["last_result"] != "ok":
            issues.append({"summary": f"Backup of {b['vm']} failed", "severity": "medium",
                           "action": {"type": "rerun_backup", "vm": b["vm"]}})
    return {"issues": issues}


def route_after_assess(state: TriageState) -> str:
    return "propose_fix" if any(i["action"] for i in state["issues"]) else "report"


def propose_fix(state: TriageState) -> dict:
    first = next(i for i in state["issues"] if i["action"])
    return {"proposed_action": first["action"]}


def human_approval(state: TriageState) -> dict:
    decision = interrupt({"proposed_action": state["proposed_action"],
                          "question": "Approve this action? (approve/reject)"})
    return {"approved": decision == "approve"}


def route_after_approval(state: TriageState) -> str:
    return "run_fix" if state["approved"] else "report"


def run_fix(state: TriageState) -> dict:
    action = state["proposed_action"]
    if action["type"] == "restart_vm":
        new_status, msg = restart_vm(state["status"], action["vm_id"])
        return {"status": new_status, "action_result": msg}
    return {"action_result": f"No automated fix for {action['type']} yet; flagged for manual action"}


def report(state: TriageState) -> dict:
    lines = [f"- [{i['severity']}] {i['summary']}" for i in state["issues"]] or ["- All systems healthy"]
    if state.get("proposed_action"):
        outcome = state.get("action_result") or "Fix rejected; no action taken"
        lines.append(f"Action: {outcome}")
    return {"report": "\n".join(lines)}


builder = StateGraph(TriageState)
for name, fn in [("collect", collect), ("assess", assess), ("propose_fix", propose_fix),
                 ("human_approval", human_approval), ("run_fix", run_fix), ("report", report)]:
    builder.add_node(name, fn)

builder.add_edge(START, "collect")
builder.add_edge("collect", "assess")
builder.add_conditional_edges("assess", route_after_assess, ["propose_fix", "report"])
builder.add_edge("propose_fix", "human_approval")
builder.add_conditional_edges("human_approval", route_after_approval, ["run_fix", "report"])
builder.add_edge("run_fix", "report")
builder.add_edge("report", END)

graph = builder.compile(checkpointer=InMemorySaver())
