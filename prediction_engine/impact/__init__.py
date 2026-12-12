"""Módulos de impacto territorial: vulnerabilidade, grafos viários e logística IA."""

from .logistics import optimize_resource_allocation
from .logistics_ai import run_ai_logistics_plan, triage_citizen_reports
from .mobility_graph import PelotasMobilityGraph
from .vulnerability import compute_sector_vulnerability, compute_territory_priority

__all__ = [
    "compute_sector_vulnerability",
    "compute_territory_priority",
    "PelotasMobilityGraph",
    "optimize_resource_allocation",
    "run_ai_logistics_plan",
    "triage_citizen_reports",
]
