"""AURELIUS CAPITAL agents package: rule-based multi-agent committee."""

from .base import AgentTask, Analysis, BaseAgent, TaskQueue, VALID_STATUSES
from .roles import (
    CIOAgent,
    ChiefEconomistAgent,
    ChiefRiskOfficerAgent,
    CryptoAnalystAgent,
    GoldAnalystAgent,
    StatisticalAuditorAgent,
    all_agents,
)

__all__ = [
    "AgentTask",
    "Analysis",
    "BaseAgent",
    "TaskQueue",
    "VALID_STATUSES",
    "CIOAgent",
    "ChiefEconomistAgent",
    "GoldAnalystAgent",
    "CryptoAnalystAgent",
    "ChiefRiskOfficerAgent",
    "StatisticalAuditorAgent",
    "all_agents",
]
