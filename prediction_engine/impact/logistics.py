"""
Otimização logística de alocação de recursos e suprimentos (NEXO — Pós/Preparação).

Calcula plano priorizado de despacho (água potável, cestas básicas, colchões/kits dormitório,
lonas/telhas e equipes/barcos) considerando:
- demanda estimada nos abrigos ativos e setores prioritários;
- estoque disponível nos hubs municipais;
- custo de deslocamento / isolamento obtido do grafo viário NetworkX.
"""

from __future__ import annotations

from typing import Any

DEFAULT_HUB_INVENTORY = {
    "agua_potavel_l": {"label": "Água Potável", "unit": "litros", "available": 40000},
    "cestas_basicas": {"label": "Cestas Básicas", "unit": "unidades", "available": 1200},
    "colchoes_kits": {"label": "Colchões / Kits Dormitório", "unit": "kits", "available": 900},
    "lonas_telhas": {"label": "Lonas e Kits Emergenciais", "unit": "kits", "available": 450},
    "kits_higiene": {"label": "Kits de Higiene e Limpeza", "unit": "kits", "available": 1100},
}


def optimize_resource_allocation(
    *,
    shelters: list[dict[str, Any]],
    sector_results: list[dict[str, Any]],
    graph_summary: dict[str, Any],
    inventory: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Aloca suprimentos com restrição de capacidade/estoque priorizando:
    1) abrigos com ocupação ativa (necessidade imediata de água, alimentação e dormitório);
    2) setores críticos ou potencialmente isolados (necessidade de pré-posicionamento e lonas/água).
    """
    stock = {
        k: dict(v) for k, v in (inventory or DEFAULT_HUB_INVENTORY).items()
    }
    remaining = {k: int(v["available"]) for k, v in stock.items()}
    travel_costs = graph_summary.get("travel_costs_km", {})
    isolated_set = set(graph_summary.get("isolated_ids", []))

    allocations: list[dict[str, Any]] = []

    # 1. Demandas para abrigos ativos (ordenados por ocupação / taxa de lotação)
    active_shelters = sorted(
        shelters,
        key=lambda sh: (
            -(int(sh.get("current_occupancy", 0)) / max(1, int(sh.get("capacity", 100)))),
            -int(sh.get("current_occupancy", 0)),
        ),
    )
    for sh in active_shelters:
        occ = int(sh.get("current_occupancy", 0))
        if occ <= 0:
            continue
        # Parâmetros referenciais de ajuda humanitária (48h de autonomia)
        water_need = occ * 6  # 3L/pessoa/dia * 2 dias
        food_need = max(1, round(occ / 3.5))  # ~1 cesta por família
        mattress_need = max(0, occ - int(sh.get("mattresses_ready", occ // 2)))
        hygiene_need = max(1, round(occ / 3.0))

        for item_key, need in [
            ("agua_potavel_l", water_need),
            ("cestas_basicas", food_need),
            ("colchoes_kits", mattress_need),
            ("kits_higiene", hygiene_need),
        ]:
            if need <= 0 or remaining[item_key] <= 0:
                continue
            qty = min(need, remaining[item_key])
            remaining[item_key] -= qty
            allocations.append(
                {
                    "destination_type": "abrigo",
                    "destination_id": str(sh["id"]),
                    "destination_name": sh["name"],
                    "item_key": item_key,
                    "item_label": stock[item_key]["label"],
                    "quantity": int(qty),
                    "unit": stock[item_key]["unit"],
                    "priority": "high" if occ >= 100 else "medium",
                    "access_mode": "terrestre",
                    "rationale": f"{occ} pessoas acolhidas (capacidade {sh.get('capacity', 160)})",
                }
            )

    # 2. Pré-posicionamento em setores críticos / isolados
    ranked_sectors = sorted(
        [s for s in sector_results if s["impact"]["priority"] in ("critical", "high")],
        key=lambda s: (-s["impact"]["priority_score"], -s["exposure"]["population"]),
    )
    for sr in ranked_sectors[:6]:
        sid = sr["territory_id"]
        exp_pop = int(sr["exposure"]["population"])
        if exp_pop <= 0:
            continue
        is_iso = sid in isolated_set
        dist_km = travel_costs.get(sid)
        access_mode = "fluvial_ou_aereo_preventivo" if is_iso else f"terrestre (~{dist_km or '?'} km)"

        families_est = max(5, round(exp_pop / 40.0))  # fração de atenção imediata preventiva
        for item_key, need in [
            ("agua_potavel_l", families_est * 20),
            ("lonas_telhas", min(80, families_est)),
            ("cestas_basicas", min(120, families_est)),
        ]:
            if need <= 0 or remaining[item_key] <= 0:
                continue
            qty = min(need, remaining[item_key])
            remaining[item_key] -= qty
            allocations.append(
                {
                    "destination_type": "setor",
                    "destination_id": sid,
                    "destination_name": sr["short_name"],
                    "item_key": item_key,
                    "item_label": stock[item_key]["label"],
                    "quantity": int(qty),
                    "unit": stock[item_key]["unit"],
                    "priority": "critical" if is_iso else sr["impact"]["priority"],
                    "access_mode": access_mode,
                    "rationale": (
                        "Comunidade potencialmente isolada — pré-posicionamento prioritário"
                        if is_iso
                        else f"Exposição simulada ~{exp_pop} pessoas (prioridade {sr['impact']['priority']})"
                    ),
                }
            )

    stock_summary = [
        {
            "item_key": k,
            "label": v["label"],
            "unit": v["unit"],
            "initial": int(v["available"]),
            "allocated": int(v["available"]) - remaining[k],
            "remaining": remaining[k],
        }
        for k, v in stock.items()
    ]

    return {
        "allocations": allocations,
        "stock_summary": stock_summary,
        "total_dispatch_orders": len(allocations),
        "caveat": "Alocação baseada em ocupação informada dos abrigos e cenário condicional simulado; exige validação operacional antes do despacho.",
    }
