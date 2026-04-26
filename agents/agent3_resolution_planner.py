"""
Agent 3: Resolution Planner Agent
Takes Agent 1 diagnosis + Agent 2 solutions and uses Gemini
to produce a safe, ordered, operator-ready remediation plan.
"""

import os
import json
import google.generativeai as genai
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()


def plan_resolution(agent1_output: dict, agent2_output: dict) -> dict:
    """Ask Gemini to select best solution and write step-by-step instructions."""

    genai.configure(api_key=os.environ["GEMINI_API_KEY"])
    model = genai.GenerativeModel("gemini-2.5-flash")

    # Serialize inputs for the prompt
    solutions_summary = json.dumps(
        [
            {
                "title": s["title"],
                "pros": s["pros"],
                "cons": s["cons"],
                "risk_level": s["risk_level"],
                "recommended_order": s["recommended_order"],
                "source_url": s["source_url"],
            }
            for s in agent2_output["solutions"]
        ],
        indent=2,
    )

    # ---- VISIBLE PROMPT ----
    prompt = f"""
You are a senior on-call SRE writing a live incident runbook for operators
who will execute this plan right now on a production Linux server.

The stack is: FastAPI + gunicorn + uvicorn workers + SQLAlchemy QueuePool + PostgreSQL + nginx.

== INCIDENT DIAGNOSIS (from Agent 1) ==
Root Cause   : {agent1_output['root_cause']}
Confidence   : {agent1_output['confidence']}
Affected     : {', '.join(agent1_output.get('affected_components', []))}
Timeline     : {agent1_output.get('timeline_summary', 'N/A')}

Key Evidence:
{chr(10).join('- ' + e for e in agent1_output.get('evidence', [])[:6])}

== SOLUTION OPTIONS (from Agent 2, ordered safest-first) ==
{solutions_summary}

== YOUR TASK ==
1. Select the safest and most practical set of fixes for an ACTIVE production incident.
2. Write a step-by-step operator runbook covering:
   a. Immediate stabilization (stop the bleeding)
   b. Root cause fix
   c. Verification
3. Include pre-checks, the fix steps, post-fix validation, and rollback.

Rules:
- Step 1 must be an immediate stabilization action that does not require a code deploy.
- Separately call out any step that requires a code change and mark it as [CODE DEPLOY REQUIRED].
- Flag any step that requires downtime with [DOWNTIME RISK].
- Include actual shell commands where possible (systemctl, psql, curl, etc.).
- Assume the operator has SSH access to the server but NOT direct DB superuser access yet.

Respond strictly as a JSON object with this schema:
{{
  "recommended_solution": "<title of chosen immediate fix>",
  "rationale": "<why this solution was chosen over alternatives>",
  "pre_checks": [
    {{"step": 1, "action": "<check>", "command": "<shell command or N/A>"}}
  ],
  "remediation_steps": [
    {{"step": 1, "action": "<what to do>", "command": "<shell command or N/A>", "downtime_risk": false, "code_deploy_required": false}}
  ],
  "post_fix_validation": [
    {{"step": 1, "action": "<what to verify>", "command": "<shell command or N/A>"}}
  ],
  "rollback_plan": "<what to do if fix makes things worse>",
  "estimated_resolution_time": "<e.g. 10-15 minutes>",
  "safety_notes": ["<caution 1>", ...]
}}
"""
    # ---- END PROMPT ----

    response = model.generate_content(prompt)
    raw = response.text.strip()

    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    return json.loads(raw)


def format_report(agent1: dict, agent2: dict, plan: dict) -> str:
    """Render a human-readable incident report."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "=" * 70,
        "  INCIDENT RESPONSE REPORT",
        f"  Generated: {now}",
        "=" * 70,
        "",
        "── DIAGNOSIS (Agent 1) ──────────────────────────────────────────────",
        f"Root Cause : {agent1['root_cause']}",
        f"Confidence : {agent1['confidence']}",
        f"Affected   : {', '.join(agent1.get('affected_components', []))}",
        f"Timeline   : {agent1.get('timeline_summary', 'N/A')}",   # ← add this line
        "",
        "Key Evidence:",
    ]
    lines += [
        "",
        "── SOLUTION CHOSEN (Agent 3) ────────────────────────────────────────",
        f"Solution   : {plan['recommended_solution']}",
        f"Rationale  : {plan['rationale']}",
        f"Est. Time  : {plan['estimated_resolution_time']}",
        "",
        "── PRE-CHECKS ───────────────────────────────────────────────────────",
    ]
    for pc in plan.get("pre_checks", []):
        cmd = f"  $ {pc['command']}" if pc.get("command") and pc["command"] != "N/A" else ""
        lines.append(f"  {pc['step']}. {pc['action']}")
        if cmd:
            lines.append(cmd)

    lines.append("")
    lines.append("── REMEDIATION STEPS ────────────────────────────────────────────────")
    for rs in plan.get("remediation_steps", []):
        dr = " [⚠ DOWNTIME RISK]" if rs.get("downtime_risk") else ""
        cmd = f"  $ {rs['command']}" if rs.get("command") and rs["command"] != "N/A" else ""
        lines.append(f"  {rs['step']}. {rs['action']}{dr}")
        if cmd:
            lines.append(cmd)

    lines.append("")
    lines.append("── POST-FIX VALIDATION ──────────────────────────────────────────────")
    for pv in plan.get("post_fix_validation", []):
        cmd = f"  $ {pv['command']}" if pv.get("command") and pv["command"] != "N/A" else ""
        lines.append(f"  {pv['step']}. {pv['action']}")
        if cmd:
            lines.append(cmd)

    lines += [
        "",
        "── ROLLBACK ─────────────────────────────────────────────────────────",
        f"  {plan.get('rollback_plan', 'N/A')}",
        "",
        "── SAFETY NOTES ─────────────────────────────────────────────────────",
    ]
    for note in plan.get("safety_notes", []):
        lines.append(f"  ⚠  {note}")

    lines += [
        "",
        "── SOURCES USED (Agent 2) ───────────────────────────────────────────",
    ]
    for url in agent2.get("sources_used", []):
        lines.append(f"  • {url}")

    lines.append("=" * 70)
    return "\n".join(lines)


def run(agent1_output: dict, agent2_output: dict) -> dict:
    print("\n" + "="*60)
    print("AGENT 3: RESOLUTION PLANNER AGENT")
    print("="*60)

    print("[+] Sending Agent 1 + Agent 2 outputs to Gemini for planning...")
    plan = plan_resolution(agent1_output, agent2_output)

    print(f"\n[RESULT] Recommended: {plan['recommended_solution']}")
    print(f"[RESULT] Steps: {len(plan.get('remediation_steps', []))}")
    print(f"[RESULT] Est. time: {plan['estimated_resolution_time']}")

    report = format_report(agent1_output, agent2_output, plan)
    return {"plan": plan, "report": report}


if __name__ == "__main__":
    # Minimal test
    a1 = {
        "root_cause": "DB pool exhausted",
        "confidence": "HIGH",
        "affected_components": ["PostgreSQL", "Redis"],
        "evidence": ["connection pool exhausted - all 20/20 connections in use"],
        "keywords_for_research": ["database connection pool"],
    }
    a2 = {
        "agent1_root_cause": "DB pool exhausted",
        "solutions": [],
        "sources_used": [],
    }
    result = run(a1, a2)
    print(result["report"])