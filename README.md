# Homelab triage agent

A small LangGraph agent that checks the health of a (mock) homelab, works out what's wrong and how serious it is, and proposes a fix. Anything that would change the system **pauses for human approval** first. Evaluation is done in LangSmith, through both the SDK and the UI.

I wanted to build something practical that I'd actually use, based on my own homelab, rather than a theoretical example.

All data is mock. The tools read JSON scenario files rather than calling real Proxmox or Home Assistant APIs, so every run is repeatable and no real infrastructure data is sent anywhere.

## How it works

```mermaid
flowchart LR
    collect[Collect status] --> assess[Assess issues<br/>LLM, structured output]
    assess -->|healthy or low| report[Report]
    assess -->|needs action| propose[Propose fix]
    propose --> approval{{Human approval<br/>interrupt}}
    approval -->|approved| fix[Run fix]
    approval -->|rejected| report
    fix --> report
```

- **State** carries the scenario, status snapshot, issues found, proposed action, approval decision, action result and final report.
- **Assess** uses Claude Haiku 5.5 with structured output (a Pydantic schema), so the rest of the graph receives typed issues rather than free text.
- **Conditional edges** route on the assessment and on the approval decision.
- **Human approval** uses a LangGraph `interrupt`. A checkpointer saves the graph's state while it waits, and the run resumes with `Command(resume=...)`.
- **A code rule after the LLM:** low-severity issues never trigger an action. Where a rule can be enforced in code, it isn't left to the prompt.

## Running it

Requires Python 3.10+.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your Anthropic and LangSmith keys
```

EU LangSmith accounts also need `LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com`.

```bash
python run.py healthy         # no issues, no pause
python run.py vm_stopped      # pauses for approval, then restarts the VM
python run.py disk_critical   # pauses for approval; try rejecting it
```

Scenarios live in `scenarios/`.

## Evaluation

- **Dataset:** `triage-scenarios`, created by `make_dataset.py`. 8 scenarios, each with the expected maximum severity, expected action and expected route (approval or straight to report). They include tricky cases: a VM that is *meant* to be off, a harmless deprecation warning in the logs, and missing status data.
- **Code evaluators (SDK):** `severity_correct`, `action_correct`, `route_correct`.
- **LLM-as-judge (built in the UI):** Claude Sonnet 5.5, a stronger model than the agent's. It checks that every problem in the report is supported by the status data, and that nothing real is left out.
- **Approval during evaluation:** there's nobody to approve in an automated run, so the target auto-approves. `route_correct` still checks whether the pause *happened* when it should have.
- **Repetitions:** each scenario runs 3 times, because results vary between runs.

```bash
python evaluate.py <experiment-prefix>
```

## Results

| Experiment | Action | Route | Severity | Judge | What changed |
|---|---|---|---|---|---|
| v1-baseline (2 runs) | 0.94 | 0.94 | 0.88 | – | First baseline |
| v1-baseline-fixed-eval (3 runs) | 0.88 | 0.88 | 0.88 | 0.88 | Judge given the right data; agent unchanged |
| v2 | 1.00 | 1.00 | 0.88 | 1.00 | Missing data flagged; low severity never acts |
| v3 | 1.00 | 1.00 | 1.00 | 1.00 | Log warnings mentioned at low severity |

What each step found:
- **v1:** `missing_data` failed every time, because the agent treated "no data" as "no problems". `disk_warning` failed only *sometimes*: it rated 82% disk usage as low on every run, but on some runs still proposed a cleanup.
- **Evaluation fix:** the judge failed `vm_stopped` and said the report had invented a stopped VM. It had been given the status *after* the fix ran. Once it was given the snapshot the agent actually assessed, the verdict was correct. Same agent, corrected judge.
- **v2:** fixed both failures, but `ambiguous_log` regressed from `low` to `none`. The new "return no issues if everything is fine" wording made the model drop the deprecation warning.
- **v3:** an explicit instruction to mention log warnings at low severity, without acting on them. Every evaluator now passes, with no regressions.

## Notes and limitations

- **Mock tools only.** The obvious next step is swapping them for real Proxmox and Home Assistant calls. The tool functions are kept separate from the graph so that's a contained change.
- **No retry loop yet.** The plan was to re-check after a fix and retry if it didn't work; it was cut for time.
- **Small dataset.** 8 scenarios is enough to show the method, not to be confident about every edge case.
- **Commit history:** the evaluation files and the fix to the judge's input landed in the v2 commit, alongside the v2 agent changes. The experiments `v1-baseline-fixed-eval` and `v2` were run separately to measure each change on its own.
- Tags `v1-baseline`, `v2` and `v3` mark the code behind each experiment.
