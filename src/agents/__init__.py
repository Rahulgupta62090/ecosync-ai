"""Agents module - EcoSync AI agent implementations"""

from .base import BaseAgent, AgentRegistry
from .ingestion_agent import IngestionAgent
from .marketplace_agent import MarketplaceAgent
from .compliance_agent import ComplianceAgent

# Keep backward-compatible aliases for legacy scripts if needed
DataAnalystAgent = IngestionAgent
FinanceAgent = ComplianceAgent
RiskAgent = ComplianceAgent

__all__ = [
    'BaseAgent',
    'AgentRegistry',
    'IngestionAgent',
    'MarketplaceAgent',
    'ComplianceAgent',
    'DataAnalystAgent',
    'FinanceAgent',
    'RiskAgent'
]
