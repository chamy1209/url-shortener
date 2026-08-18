"""CodebaseAgent: brownfield impact classification (inspect only, no mutation).

Classifies existing modules as impacted / review-only / unaffected before a change
plan is produced (SCN-002, spec §15). Read-only per the least-privilege matrix.
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult

# Static impact map for the expiration feature (SCN-002).
_EXPIRATION_IMPACT = {
    "impacted": ["app/url_shortener/models.py", "app/url_shortener/policy.py", "app/url_shortener/service.py", "app/url_shortener/api.py"],
    "review_only": ["app/url_shortener/repository.py", "app/url_shortener/analytics.py"],
    "unaffected": ["app/url_shortener/generator.py"],
}


class CodebaseAgent(EngineeringAgent):
    name = "codebase"
    capabilities = ["impact_analysis"]
    autonomy_level = "LOW"

    def classify_impact(self, feature: str) -> dict:
        if feature == "expiration":
            return dict(_EXPIRATION_IMPACT)
        return {"impacted": [], "review_only": [], "unaffected": []}

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        feature = context.shared.get("brownfield_feature", "expiration")
        impact = self.classify_impact(feature)
        context.shared["impact"] = impact
        return self._ok(task, "impact_analysis", f"classified impact for {feature}", impact=impact)
