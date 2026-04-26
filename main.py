"""
main.py — Orchestrator
Runs Agents 1 → 2 → 3 in sequence, passing structured handoffs.
Writes final report to output/incident_report.md
"""

import json
import os
from agents.agent1_log_analyzer import run as run_agent1
from agents.agent2_solution_researcher import run as run_agent2
from agents.agent3_resolution_planner import run as run_agent3


def main():
    print("\n🚨 INCIDENT RESPONSE SYSTEM — STARTING\n")

    # ── Agent 1 ──────────────────────────────────────────
    agent1_output = run_agent1(log_dir="logs")

    # ── Agent 2 ──────────────────────────────────────────
    agent2_output = run_agent2(agent1_output)

    # ── Agent 3 ──────────────────────────────────────────
    agent3_output = run_agent3(agent1_output, agent2_output)

    # ── Save outputs ─────────────────────────────────────
    os.makedirs("output", exist_ok=True)

    with open("output/agent1_diagnosis.json", "w") as f:
        json.dump(agent1_output, f, indent=2)

    with open("output/agent2_research.json", "w") as f:
        json.dump(agent2_output, f, indent=2)

    with open("output/agent3_plan.json", "w") as f:
        json.dump(agent3_output["plan"], f, indent=2)

    with open("output/incident_report.md", "w") as f:
        f.write(agent3_output["report"])

    print("\n\n" + agent3_output["report"])
    print("\n✅ Outputs saved to output/")
    print("   • output/agent1_diagnosis.json")
    print("   • output/agent2_research.json")
    print("   • output/agent3_plan.json")
    print("   • output/incident_report.md")


if __name__ == "__main__":
    main()