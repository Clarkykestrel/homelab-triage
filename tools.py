import copy
import json
from pathlib import Path

SCENARIO_DIR = Path(__file__).parent / "scenarios"


def get_status(scenario: str) -> dict:
    """Return the homelab status snapshot for a scenario."""
    return json.loads((SCENARIO_DIR / f"{scenario}.json").read_text())


def restart_vm(status: dict, vm_id: int) -> tuple[dict, str]:
    """Mock restart: returns an updated copy of the status and a result message."""
    new_status = copy.deepcopy(status)
    for vm in new_status["vms"]:
        if vm["id"] == vm_id:
            vm["status"] = "running"
            return new_status, f"Restarted VM {vm_id} ({vm['name']})"
    return new_status, f"VM {vm_id} not found"
