"""
Agent 1: Log Analysis Agent
Reads all three log files and uses Gemini to diagnose the root cause.
Outputs a structured dictionary handed off to Agent 2.
"""

import os
import json
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

def read_logs(log_dir: str) -> dict:
    """Read all log files from the given directory."""
    logs = {}
    for filename in ["nginx-access.log", "nginx-error.log", "app-error.log"]:
        path = os.path.join(log_dir, filename)
        with open(path, "r") as f:
            logs[filename] = f.read()
    return logs

def analyze_logs(logs: dict) -> dict:
    """Send logs to Gemini for root cause analysis."""
    
    genai.configure(api_key=os.environ["GEMINI_API_KEY"])
    model = genai.GenerativeModel("gemini-2.5-flash")

    # ---- VISIBLE PROMPT ----
    prompt = f"""

You are a senior site-reliability engineer performing a live incident investigation.

Analyze the following three log files from a production Python/FastAPI service
running behind nginx with gunicorn+uvicorn workers and a PostgreSQL database
accessed via SQLAlchemy QueuePool.

The incident window is approximately 11:40 to 11:44 UTC+0530 on 2026-03-17.
Users are reporting 504/502 errors on /api/v1/portfolio/summary, /api/v1/auth/login,
and /api/v1/orders/rebalance. The ELB health check intermittently passes.

=== nginx-access.log ===
{logs['nginx-access.log']}

=== nginx-error.log ===
{logs['nginx-error.log']}

=== app-error.log ===
{logs['app-error.log']}

Pay special attention to:
- Any recent deployments mentioned in the logs
- DB session lifecycle warnings (session leaks, sessions not returning to pool)
- The sequence of pool exhaustion events
- Whether health checks passing while API endpoints fail (split-brain behavior)
- Code paths mentioned in warnings (e.g. specific service files and line numbers)

Your task:
1. Identify the most likely root cause with a precise technical explanation.
2. List the top 5-7 log evidence lines (quote them exactly) that support this.
3. Note any alternate hypotheses or missing evidence.
4. Assign a confidence level: LOW / MEDIUM / HIGH.
5. Identify keywords that Agent 2 should research for fixes.

Respond strictly as a JSON object with this schema:
{{
  "root_cause": "<one-sentence precise summary>",
  "evidence": ["<exact log line 1>", "<exact log line 2>", ...],
  "alternate_hypotheses": ["<hypothesis 1>", ...],
  "confidence": "HIGH|MEDIUM|LOW",
  "affected_components": ["<component1>", ...],
  "keywords_for_research": ["<keyword1>", "<keyword2>", ...],
  "timeline_summary": "<2-3 sentence narrative of how the incident unfolded>"
}}

"""
    # ---- END PROMPT ----

    response = model.generate_content(prompt)
    raw = response.text.strip()

    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    result = json.loads(raw)
    return result


def run(log_dir: str = "logs") -> dict:
    print("\n" + "="*60)
    print("AGENT 1: LOG ANALYSIS AGENT")
    print("="*60)

    logs = read_logs(log_dir)
    print(f"[+] Loaded {len(logs)} log files")

    print("[+] Sending logs to Gemini for root cause analysis...")
    diagnosis = analyze_logs(logs)

    print(f"\n[RESULT] Root Cause: {diagnosis['root_cause']}")
    print(f"[RESULT] Confidence: {diagnosis['confidence']}")
    print(f"[RESULT] Affected: {', '.join(diagnosis['affected_components'])}")
    print(f"[RESULT] Keywords: {', '.join(diagnosis['keywords_for_research'])}")

    return diagnosis


if __name__ == "__main__":
    result = run()
    print("\n[HANDOFF TO AGENT 2]:")
    print(json.dumps(result, indent=2))