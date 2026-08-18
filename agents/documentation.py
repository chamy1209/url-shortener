"""DocumentationAgent: generates docs; must not mutate code."""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult


class DocumentationAgent(EngineeringAgent):
    name = "documentation"
    capabilities = ["generate_docs"]
    autonomy_level = "LOW"

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        doc = {
            "title": "URL Shortener",
            "endpoints": ["POST /api/urls", "GET /{short_code}", "GET /api/urls/{code}/analytics", "DELETE /api/urls/{code}", "GET /health"],
        }
        context.shared["documentation"] = doc
        return self._ok(task, "generate_docs", "documentation generated", doc=doc)
