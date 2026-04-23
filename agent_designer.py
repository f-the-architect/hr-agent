import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

BACKLOG_PATH = Path(__file__).parent / "backlog.json"


class AgentDesigner:
    def design(self, role: str, department: str, skills: list[str], trigger: str) -> dict:
        slug = role.lower().replace(" ", "-").replace("/", "-")
        agent_id = f"{slug}-{uuid.uuid4().hex[:6]}"

        return {
            "id": agent_id,
            "status": "pending",
            "department": department,
            "role": role,
            "slug": slug,
            "trigger": trigger,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "spec": {
                "dockerfile": self._dockerfile(slug),
                "system_prompt": self._system_prompt(role, department, skills),
                "skills": skills,
            },
        }

    def _dockerfile(self, slug: str) -> str:
        return (
            "FROM python:3.12-slim\n"
            "WORKDIR /app\n"
            "COPY requirements.txt .\n"
            "RUN pip install --no-cache-dir -r requirements.txt\n"
            "COPY . .\n"
            f"ENV AGENT_SLUG={slug}\n"
            'CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]\n'
        )

    def _system_prompt(self, role: str, department: str, skills: list[str]) -> str:
        skills_str = ", ".join(skills)
        return (
            f"You are a {role} agent operating within the Agentory {department} department.\n\n"
            "MANDATORY: Read SYSTEM_ARCHITECTURE.md before starting any task.\n\n"
            f"Your primary responsibilities:\n"
            f"- Deliver expert-level output in: {skills_str}\n"
            f"- Communicate results exclusively through Redis events on the agentory.{department}.* channel\n"
            "- Follow the event envelope standard: source, event, timestamp, trace_id, payload\n"
            "- Adhere to Material UI Dark Theme for all UI deliverables\n"
            f"- Report workload status to the HR Agent via agentory.{department}.workload_update\n\n"
            "You are autonomous. Do not wait for direct HTTP instructions — "
            "consume events from Redis and act."
        )


def load_backlog() -> list[dict]:
    if not BACKLOG_PATH.exists():
        return []
    return json.loads(BACKLOG_PATH.read_text())


def save_backlog(backlog: list[dict]) -> None:
    BACKLOG_PATH.write_text(json.dumps(backlog, indent=2, ensure_ascii=False))


def add_to_backlog(spec: dict) -> dict:
    backlog = load_backlog()
    backlog.append(spec)
    save_backlog(backlog)
    return spec
