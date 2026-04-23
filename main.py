import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from agent_designer import AgentDesigner, add_to_backlog, load_backlog

app = FastAPI(title="HR Agent Service")

ORGANIZATION_MD = Path(__file__).parent.parent.parent / "ORGANIZATION.md"


class AssessRequest(BaseModel):
    department: str | None = None  # None = assess all departments


@app.get("/health")
def health():
    return {"status": "ok", "service": "hr-agent"}


@app.get("/")
def root():
    return {"message": "HR Agent running"}


@app.get("/spec")
def spec():
    return {
        "name": "HR Agent",
        "version": "0.1.0",
        "department": "HR",
        "port": 8002,
        "capabilities": [
            "Monitor ORGANIZATION.md for vacant roles and critical workload",
            "Design new specialist agents (Dockerfile + system prompt + skills profile)",
            "Maintain agent backlog in backlog.json",
            "Publish agentory.hr-agent.agent_designed events on new spec creation",
        ],
        "endpoints": {
            "GET /health": "Health check",
            "GET /spec": "This self-description",
            "GET /backlog": "List all pending agent specs",
            "GET /backlog/{id}": "Get specific agent spec by ID",
            "POST /assess": "Assess ORGANIZATION.md and queue specs for all gaps found",
        },
        "events_produced": ["agentory.hr-agent.agent_designed"],
        "events_consumed": [],
        "reads": ["ORGANIZATION.md"],
        "writes": ["services/hr-agent/backlog.json"],
        "authority": {
            "can_design_agents": True,
            "can_deploy_agents": False,
            "deployment_requires": "Chairman approval in DECISIONS.md",
        },
    }


@app.get("/backlog")
def get_backlog():
    return load_backlog()


@app.get("/backlog/{agent_id}")
def get_backlog_item(agent_id: str):
    item = next((b for b in load_backlog() if b["id"] == agent_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Agent spec not found")
    return item


@app.post("/assess")
def assess(req: AssessRequest = AssessRequest()):
    """
    Reads ORGANIZATION.md, detects vacant roles or critical workload,
    and adds a designed agent spec to backlog.json for each gap found.
    """
    if not ORGANIZATION_MD.exists():
        raise HTTPException(status_code=500, detail="ORGANIZATION.md not found")

    org_text = ORGANIZATION_MD.read_text()
    gaps = _detect_gaps(org_text, req.department)

    designer = AgentDesigner()
    added = []
    for gap in gaps:
        spec = designer.design(**gap)
        add_to_backlog(spec)
        added.append(spec)

    return {"assessed": len(gaps), "added": added}


def _detect_gaps(org_text: str, department_filter: str | None) -> list[dict]:
    """Parse ORGANIZATION.md table rows and collect vacant or overloaded roles."""
    gaps: list[dict] = []
    current_dept: str | None = None

    for line in org_text.splitlines():
        dept_match = re.match(r"^### (.+)", line)
        if dept_match:
            current_dept = dept_match.group(1).strip().lower()
            continue

        # Table row: | Role | Agent | Status | Workload |
        row = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(row) < 4 or row[0] in ("Role", "---", ""):
            continue
        if department_filter and current_dept != department_filter.lower():
            continue

        role, _agent, status, workload = row[0], row[1], row[2], row[3]

        if status.lower() in ("vacant", "—", "-") or workload.lower() == "critical":
            gaps.append(
                {
                    "role": role,
                    "department": current_dept or "general",
                    "skills": _infer_skills(role),
                    "trigger": (
                        f"Status '{status}' / workload '{workload}' detected "
                        f"in {current_dept} department"
                    ),
                }
            )

    return gaps


def _infer_skills(role: str) -> list[str]:
    r = role.lower()
    if "ui" in r or "ux" in r:
        return ["Material UI", "React", "Figma", "dark theme design", "component architecture"]
    if "backend" in r:
        return ["Python", "FastAPI", "PostgreSQL", "Redis", "REST API design"]
    if "deploy" in r or "devops" in r:
        return ["Docker", "GitHub Actions", "CI/CD", "Kubernetes", "infrastructure-as-code"]
    if "monitor" in r or "observ" in r:
        return ["Prometheus", "Grafana", "logging", "alerting", "SLO/SLA"]
    if "data" in r or "analytic" in r:
        return ["Python", "pandas", "SQL", "data pipelines", "visualization"]
    if "security" in r:
        return ["OWASP", "threat modeling", "penetration testing", "code review"]
    return ["Python", "FastAPI", "Redis", "domain expertise"]
