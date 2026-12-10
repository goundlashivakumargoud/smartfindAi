"""
Shared typed inter-agent communication contract for SmartFind AI.
Every specialist agent returns a structured AgentResult so the Coordinator
can combine scores, explanations, and metadata uniformly.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class AgentResult:
    agent_name: str
    score: Optional[float]
    reasons: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)
    status: str = "ok"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_name": self.agent_name,
            "score": self.score,
            "reasons": self.reasons,
            "details": self.details,
            "status": self.status,
        }
