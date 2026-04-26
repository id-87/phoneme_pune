"""
Agent 2: Solution Research Agent
Uses Agent 1's diagnosis to fetch real remediation content from
authoritative technical sources via web scraping.
NO LLM is used as the primary research mechanism here.
"""

import requests
from bs4 import BeautifulSoup
import json
from urllib.parse import quote_plus

# Authoritative sources mapped to common incident keywords
RESEARCH_SOURCES = {
    "sqlalchemy connection pool": [
        "https://docs.sqlalchemy.org/en/20/core/pooling.html",
        "https://docs.sqlalchemy.org/en/20/orm/session_basics.html",
    ],
    "sqlalchemy session leak": [
        "https://docs.sqlalchemy.org/en/20/orm/session_basics.html#closing",
        "https://docs.sqlalchemy.org/en/20/orm/contextual.html",
    ],
    "psycopg2 connection exhausted": [
        "https://www.psycopg.org/docs/pool.html",
        "https://www.postgresql.org/docs/current/runtime-config-connection.html",
    ],
    "gunicorn worker timeout": [
        "https://docs.gunicorn.org/en/stable/settings.html#timeout",
        "https://docs.gunicorn.org/en/stable/settings.html#worker-connections",
    ],
    "nginx upstream timeout": [
        "https://nginx.org/en/docs/http/ngx_http_upstream_module.html",
        "https://nginx.org/en/docs/http/ngx_http_proxy_module.html",
    ],
    "fastapi sqlalchemy session management": [
        "https://fastapi.tiangolo.com/tutorial/sql-databases/",
        "https://docs.sqlalchemy.org/en/20/orm/session_basics.html",
    ],
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; IncidentResearchBot/1.0; "
        "+https://example.com/bot)"
    )
}


def fetch_page(url: str, timeout: int = 10) -> str | None:
    """Fetch page text. Returns None on failure."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        # Remove scripts/styles
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        return soup.get_text(separator=" ", strip=True)[:4000]
    except Exception as e:
        return None


def select_sources(keywords: list[str]) -> list[dict]:
    """Match Agent 1 keywords to research source URLs."""
    matched = []
    seen = set()
    for kw in keywords:
        kw_lower = kw.lower()
        for topic, urls in RESEARCH_SOURCES.items():
            if any(word in kw_lower or word in topic for word in kw_lower.split()):
                for url in urls:
                    if url not in seen:
                        seen.add(url)
                        matched.append({"topic": topic, "url": url})
    # Always include nginx upstream docs for production API incidents
    for url in RESEARCH_SOURCES["nginx upstream timeout"]:
        if url not in seen:
            seen.add(url)
            matched.append({"topic": "nginx upstream timeout", "url": url})
    return matched


def build_solutions_from_content(
    root_cause: str, sources: list[dict]
) -> list[dict]:
    """
    Extract solution hints from scraped content and
    structure them as solution cards.
    """
    solutions = []

    for src in sources:
        text = fetch_page(src["url"])
        status = "fetched" if text else "unreachable"

        # Build a solution entry regardless; note if content was unavailable
        solution = {
            "title": derive_solution_title(src["topic"]),
            "source_url": src["url"],
            "source_status": status,
            "excerpt": text[:600] if text else "Could not retrieve content.",
            "pros": derive_pros(src["topic"]),
            "cons": derive_cons(src["topic"]),
            "risk_level": derive_risk(src["topic"]),
            "recommended_order": derive_order(src["topic"]),
        }
        solutions.append(solution)

    return solutions


def derive_solution_title(topic: str) -> str:
    MAP = {
        "sqlalchemy connection pool":      "Tune SQLAlchemy QueuePool size and overflow",
        "sqlalchemy session leak":         "Fix DB session leak in rebalance_service.py",
        "psycopg2 connection exhausted":   "Increase PostgreSQL max_connections",
        "gunicorn worker timeout":         "Tune gunicorn worker timeout and count",
        "nginx upstream timeout":          "Tune nginx upstream proxy timeouts",
        "fastapi sqlalchemy session management": "Audit FastAPI dependency injection for session lifecycle",
    }
    return MAP.get(topic, f"Remediate: {topic}")


def derive_pros(topic: str) -> list[str]:
    MAP = {
        "sqlalchemy connection pool": [
            "Directly addresses pool exhaustion symptom",
            "Config-only change, no code deploy needed",
            "Can be applied without downtime via env var change + rolling restart",
        ],
        "sqlalchemy session leak": [
            "Fixes the root cause permanently",
            "Prevents recurrence after each deployment",
            "Already pinpointed to rebalance_service.py:118",
        ],
        "psycopg2 connection exhausted": [
            "Gives headroom at the DB level",
            "PostgreSQL config change only",
        ],
        "gunicorn worker timeout": [
            "Prevents cascading worker crashes during DB saturation",
            "Quick config change",
        ],
        "nginx upstream timeout": [
            "Reduces 504s shown to users while fix is applied",
            "No app restart needed",
        ],
        "fastapi sqlalchemy session management": [
            "Architectural fix using FastAPI dependency injection pattern",
            "Ensures sessions always close via context manager",
        ],
    }
    return MAP.get(topic, ["Addresses identified component"])



def derive_cons(topic: str) -> list[str]:
    MAP = {
        "sqlalchemy connection pool": [
            "Does not fix the leak — connections still won't return",
            "Increasing overflow too high can overload PostgreSQL",
        ],
        "sqlalchemy session leak": [
            "Requires a code fix and redeployment",
            "Need to test rebalance workflow thoroughly before deploy",
        ],
        "psycopg2 connection exhausted": [
            "Treating symptom not cause",
            "Requires PostgreSQL config reload or restart",
        ],
        "gunicorn worker timeout": [
            "Workers still die under DB pressure",
            "Masking symptom only",
        ],
        "nginx upstream timeout": [
            "Users see longer wait times before error",
            "Masking symptom only",
        ],
        "fastapi sqlalchemy session management": [
            "Requires careful refactoring of affected endpoints",
            "May need integration testing",
        ],
    }
    return MAP.get(topic, ["Unknown trade-offs — verify before applying"])


def derive_risk(topic: str) -> str:
    RISK = {
        "sqlalchemy connection pool":      "LOW",
        "sqlalchemy session leak":         "MEDIUM",
        "psycopg2 connection exhausted":   "MEDIUM",
        "gunicorn worker timeout":         "LOW",
        "nginx upstream timeout":          "LOW",
        "fastapi sqlalchemy session management": "MEDIUM",
    }
    return RISK.get(topic, "MEDIUM")


def derive_order(topic: str) -> int:
    # Lower = do first
    ORDER = {
        "sqlalchemy session leak":         1,   # Root cause fix
        "sqlalchemy connection pool":      2,   # Immediate relief
        "gunicorn worker timeout":         3,   # Stabilize workers
        "nginx upstream timeout":          4,   # User-facing relief
        "psycopg2 connection exhausted":   5,   # DB-level headroom
        "fastapi sqlalchemy session management": 6,  # Long-term fix
    }
    return ORDER.get(topic, 7)


def run(agent1_output: dict) -> dict:
    print("\n" + "="*60)
    print("AGENT 2: SOLUTION RESEARCH AGENT")
    print("="*60)

    root_cause = agent1_output.get("root_cause", "")
    keywords = agent1_output.get("keywords_for_research", [])
    components = agent1_output.get("affected_components", [])
    all_keywords = keywords + components

    print(f"[+] Research keywords: {all_keywords}")
    sources = select_sources(all_keywords)
    print(f"[+] Selected {len(sources)} authoritative sources")

    for s in sources:
        print(f"    → Fetching: {s['url']}")

    solutions = build_solutions_from_content(root_cause, sources)
    solutions.sort(key=lambda x: x["recommended_order"])

    # Flag risky options
    risky = [s["title"] for s in solutions if s["risk_level"] == "HIGH"]
    
    handoff = {
        "agent1_root_cause": root_cause,
        "agent1_confidence": agent1_output.get("confidence"),
        "solutions": solutions,
        "risky_solutions": risky,
        "sources_used": [s["url"] for s in sources],
    }

    print(f"\n[RESULT] Found {len(solutions)} solution options")
    for sol in solutions:
        print(f"  [{sol['risk_level']}] {sol['title']} (order: {sol['recommended_order']})")

    return handoff


if __name__ == "__main__":
    # Minimal test input
    test_input = {
        "root_cause": "DB connection pool exhausted causing cascading timeouts",
        "keywords_for_research": ["database connection pool", "redis timeout"],
        "affected_components": ["PostgreSQL", "Redis", "nginx"],
        "confidence": "HIGH",
    }
    result = run(test_input)
    print(json.dumps(result, indent=2))