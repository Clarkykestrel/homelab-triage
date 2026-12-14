import sys
import uuid

from dotenv import load_dotenv
load_dotenv()

from langgraph.types import Command
from graph import graph

scenario = sys.argv[1] if len(sys.argv) > 1 else "healthy"
config = {"configurable": {"thread_id": str(uuid.uuid4())},
          "run_name": f"triage:{scenario}",
          "metadata": {"scenario": scenario}}

result = graph.invoke({"scenario": scenario}, config)
while "__interrupt__" in result:
    payload = result["__interrupt__"][0].value
    print("Proposed:", payload["proposed_action"])
    answer = input(payload["question"] + " ").strip().lower()
    result = graph.invoke(Command(resume=answer), config)

print("\n" + result["report"])
