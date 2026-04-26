# Incident Response AI Agent System

A 3-agent AI pipeline that ingests production logs and produces
a structured remediation plan.


## Architecture
Agent 1 (Gemini)       Agent 2 (Web Scraping)     Agent 3 (Gemini)
Log Analysis    ──────► Solution Research    ──────► Resolution Planner
│                        │                           │
diagnosis.json         research.json               incident_report.md

## Setup

```bash

# 1. Clone / extract project
cd incident-response
#Optionally we can set a virtual environment to avoid dependency conflicts


# 2. Install dependencies
pip install -r requirements.txt

# 3. Set your API key
echo "GEMINI_API_KEY=your_key_here" > .env

# 4. Run
python main.py
```



## Output

All outputs written to `output/`:
- `agent1_diagnosis.json` — root cause, evidence, confidence
- `agent2_research.json` — solution options with sources
- `agent3_plan.json`     — structured remediation plan
- `incident_report.md`  — human-readable runbook
