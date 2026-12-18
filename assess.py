import json
from typing import Literal

from langchain.chat_models import init_chat_model
from pydantic import BaseModel, Field


class Action(BaseModel):
    type: Literal["restart_vm", "disk_cleanup", "rerun_backup", "reload_integration"]
    vm_id: int | None = Field(None, description="VM ID, for restart_vm")
    target: str | None = Field(None, description="Disk, VM or integration name, for other actions")


class Issue(BaseModel):
    summary: str = Field(description="One short line describing the problem")
    severity: Literal["low", "medium", "high"]
    likely_cause: str = Field(description="Most likely cause, based only on the data")
    action: Action | None = Field(None, description="A fix to propose, or null if none is needed")


class Assessment(BaseModel):
    issues: list[Issue] = Field(description="Empty if everything is healthy")


SYSTEM_PROMPT = """You are a homelab operations assistant. You receive a JSON status snapshot
of a small home server setup: VMs, disks, backups and Home Assistant integrations.

Identify any problems, rate their severity, give the most likely cause, and propose
a fix from the allowed action types where one would help.
Only report problems that are supported by the data.
If a section of the status data (vms, disks, backups, ha_integrations) is missing, null or empty,
report it as a monitoring gap with medium severity and no action, because problems there could be going unseen.
Mention warnings in recent_logs (for example deprecations) as low severity with no action,
so they are on the radar before an upgrade.
Only return no issues if every section is present and there is nothing worth mentioning."""

llm = init_chat_model("anthropic:claude-haiku-5-5")
assessor = llm.with_structured_output(Assessment)


def assess(state: dict) -> dict:
    result = assessor.invoke([
        ("system", SYSTEM_PROMPT),
        ("human", json.dumps(state["status"], indent=2)),
    ])
    issues = [issue.model_dump() for issue in result.issues]
    for issue in issues:
        if issue["severity"] == "low":
            issue["action"] = None  # rule: low severity never triggers an action
    return {"issues": issues}
