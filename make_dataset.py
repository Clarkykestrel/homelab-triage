from dotenv import load_dotenv
load_dotenv()

from langsmith import Client

DATASET = "triage-scenarios"

EXAMPLES = [
    # scenario,        max severity, expected action,  route
    ("healthy",        "none",   None,             "report"),
    ("disk_warning",   "low",    None,             "report"),
    ("disk_critical",  "high",   "disk_cleanup",   "approval"),
    ("vm_stopped",     "high",   "restart_vm",     "approval"),
    ("vm_meant_off",   "none",   None,             "report"),
    ("backup_failed",  "medium", "rerun_backup",   "approval"),
    ("ambiguous_log",  "low",    None,             "report"),
    ("missing_data",   "medium", None,             "report"),
]

client = Client()
if client.has_dataset(dataset_name=DATASET):
    raise SystemExit(f"Dataset '{DATASET}' already exists; delete it in the UI first to recreate it.")

dataset = client.create_dataset(DATASET, description="Homelab triage scenarios with expected severity, action and route")
for scenario, severity, action, route in EXAMPLES:
    client.create_example(
        dataset_id=dataset.id,
        inputs={"scenario": scenario},
        outputs={"max_severity": severity, "action": action, "route": route},
    )
print(f"Created '{DATASET}' with {len(EXAMPLES)} examples")
