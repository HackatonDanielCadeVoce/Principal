"""
Motor de Logística Humanitária e Despacho de Equipes com IA (NEXO — Pelotas / RS).

Combina 5 camadas 100% locais e gratuitas (sem API paga):
1. Triagem NLP & Deduplicação de relatos/danos (scikit-learn TF-IDF + Haversine)
2. Janelas preditivas de pré-posicionamento (identifica em qual horizonte cada via corta)
3. Otimização Matemática Exata MILP (scipy.optimize.milp / HiGHS) com restrições
   de estoque, capacidade de carga (kg) e compatibilidade modal (terrestre vs 4x4 vs fluvial)
4. Roteirização multi-parada sobre o grafo viário ativo (NetworkX)
5. Explicabilidade (XAI) e geração gratuita de Briefings WhatsApp / SMS para equipes.
"""

from __future__ import annotations

import math
import urllib.parse
from typing import Any

import networkx as nx
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .logistics import DEFAULT_HUB_INVENTORY
from .mobility_graph import CORE_NODES, ROAD_EDGES, _haversine_km

# Peso unitário aproximado (kg) para restrição real de carga dos veículos no MILP
ITEM_WEIGHT_KG: dict[str, float] = {
    "agua_potavel_l": 1.0,    # 1 L = 1 kg
    "cestas_basicas": 14.0,   # ~14 kg/cesta
    "colchoes_kits": 9.0,     # ~9 kg/kit dormitório
    "lonas_telhas": 18.0,     # ~18 kg/kit telha+lona
    "kits_higiene": 4.0,      # ~4 kg/kit
}

# Regras semânticas de domínio humanitário em português para extração de demandas de texto livre
NLP_DEMAND_LEXICON: dict[str, dict[str, Any]] = {
    "lonas_telhas": {
        "keywords": ["telha", "telhas", "destelhou", "destelhada", "destelhadas", "lona", "lonas", "telhado", "cobertura", "vento"],
        "urgency_boost": 18,
        "suggested_qty": 25,
        "team_skill": "entrega_telhas_vistoria",
    },
    "agua_potavel_l": {
        "keywords": ["água", "agua", "potável", "potavel", "pipa", "seca", "abastecimento", "sede", "poço", "cisterna"],
        "urgency_boost": 20,
        "suggested_qty": 600,
        "team_skill": "abastecimento_agua",
    },
    "cestas_basicas": {
        "keywords": ["comida", "alimento", "mantimento", "mantimentos", "cesta", "cestas", "fome", "abrigo", "família", "familias"],
        "urgency_boost": 16,
        "suggested_qty": 25,
        "team_skill": "entrega_mantimentos",
    },
    "colchoes_kits": {
        "keywords": ["colchão", "colchao", "colchões", "colchoes", "cobertor", "roupa", "dormir", "desabrigado", "abrigo"],
        "urgency_boost": 15,
        "suggested_qty": 20,
        "team_skill": "apoio_abrigo",
    },
    "resgate_fluvial": {
        "keywords": ["ilhado", "ilhada", "ilhados", "resgate", "barco", "bote", "idoso", "acamado", "criança", "subindo", "teto", "presa"],
        "urgency_boost": 35,
        "suggested_qty": 1,
        "team_skill": "resgate_emergencial",
    },
    "desobstrucao_via": {
        "keywords": ["ponte", "estrada", "bloqueada", "interrompida", "árvore", "arvore", "caída", "acesso", "cortada", "deslizamento"],
        "urgency_boost": 22,
        "suggested_qty": 1,
        "team_skill": "desobstrucao_4x4",
    },
}

VEHICLE_COLORS = ["#38bdf8", "#f59e0b", "#a855f7", "#10b981", "#ec4899", "#fb7185", "#22d3ee", "#facc15"]


def _build_fleet_catalog(fleet_cfg: dict[str, int] | None = None) -> list[dict[str, Any]]:
    cfg = {
        "trucks": 2,
        "pickups_4x4": 2,
        "boats": 1,
        "field_teams": 2,
        **(fleet_cfg or {}),
    }
    fleet: list[dict[str, Any]] = []
    idx = 0

    for i in range(max(0, min(6, int(cfg["trucks"])))):
        fleet.append(
            {
                "id": f"TRUCK_{i+1}",
                "name": f"Caminhão Baú 0{i+1}",
                "kind": "truck",
                "modal": "terrestre",
                "capacity_kg": 3500.0,
                "allowed_access": {"open", "degraded"},
                "speed_kmh": 34.0,
                "color": VEHICLE_COLORS[idx % len(VEHICLE_COLORS)],
            }
        )
        idx += 1

    for i in range(max(0, min(6, int(cfg["pickups_4x4"])))):
        fleet.append(
            {
                "id": f"PICKUP4X4_{i+1}",
                "name": f"Pick-up 4x4 (Telhas/Vistoria) 0{i+1}",
                "kind": "pickup_4x4",
                "modal": "terrestre_4x4",
                "capacity_kg": 1350.0,
                "allowed_access": {"open", "degraded"},
                "speed_kmh": 38.0,
                "color": VEHICLE_COLORS[idx % len(VEHICLE_COLORS)],
            }
        )
        idx += 1

    for i in range(max(0, min(5, int(cfg["boats"])))):
        fleet.append(
            {
                "id": f"BOAT_{i+1}",
                "name": f"Embarcação Defesa Civil 0{i+1}",
                "kind": "boat",
                "modal": "fluvial",
                "capacity_kg": 950.0,
                "allowed_access": {"isolated", "open", "degraded"},
                "speed_kmh": 18.0,
                "color": "#06b6d4",
            }
        )
        idx += 1

    for i in range(max(0, min(6, int(cfg["field_teams"])))):
        fleet.append(
            {
                "id": f"TEAM_{i+1}",
                "name": f"Equipe Campo & Resgate 0{i+1}",
                "kind": "field_team",
                "modal": "terrestre_ou_apoio",
                "capacity_kg": 550.0,
                "allowed_access": {"open", "degraded"},
                "speed_kmh": 40.0,
                "color": VEHICLE_COLORS[idx % len(VEHICLE_COLORS)],
            }
        )
        idx += 1

    return fleet


def triage_citizen_reports(
    reports: list[dict[str, Any]],
    damages: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Camada 1 (IA NLP + Deduplicação):
    - Classifica relatos abertos e danos em português extraindo itens e urgência (0..100);
    - Agrupa relatos duplicados usando TF-IDF cosine_similarity (scikit-learn) + Haversine.
    """
    damages = damages or []
    active_reports = [r for r in reports if r.get("status") in ("novo", "verificado")]
    triaged: list[dict[str, Any]] = []
    duplicate_clusters: list[dict[str, Any]] = []

    texts = [f"{r.get('category', '')} {r.get('description', '')}" for r in active_reports]
    sim_matrix = None
    if len(texts) >= 2:
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
            tfidf = vec.fit_transform(texts)
            sim_matrix = cosine_similarity(tfidf)
        except Exception:
            sim_matrix = None

    # Detecta duplicatas prováveis por similaridade semântica + proximidade espacial
    merged_into: dict[int, int] = {}
    for i in range(len(active_reports)):
        if i in merged_into:
            continue
        ri = active_reports[i]
        cluster_ids = [ri["id"]]
        for j in range(i + 1, len(active_reports)):
            if j in merged_into:
                continue
            rj = active_reports[j]
            d_km = _haversine_km(float(ri["lat"]), float(ri["lon"]), float(rj["lat"]), float(rj["lon"]))
            same_sector = bool(ri.get("sector_id") and ri.get("sector_id") == rj.get("sector_id"))
            cos_sim = float(sim_matrix[i, j]) if sim_matrix is not None else 0.0
            same_cat = ri.get("category") == rj.get("category")
            if (d_km <= 0.9 or same_sector) and (cos_sim >= 0.42 or (same_cat and cos_sim >= 0.22)):
                merged_into[j] = ri["id"]
                cluster_ids.append(rj["id"])
        if len(cluster_ids) > 1:
            duplicate_clusters.append(
                {
                    "primary_report_id": ri["id"],
                    "grouped_report_ids": cluster_ids,
                    "sector_id": ri.get("sector_id"),
                    "reason": "Alta similaridade textual (TF-IDF) + proximidade espacial — agrupado para evitar envio duplicado",
                }
            )

    sev_base = {"critica": 58, "alta": 44, "media": 28, "baixa": 16}
    cat_defaults = {
        "pessoa_ilhada": ["resgate_fluvial", "agua_potavel_l"],
        "dano_imovel": ["lonas_telhas"],
        "falta_agua": ["agua_potavel_l"],
        "via_bloqueada": ["desobstrucao_via"],
        "alagamento": ["cestas_basicas", "agua_potavel_l"],
    }

    extracted_demands_by_sector: dict[str, dict[str, int]] = {}

    for i, r in enumerate(active_reports):
        if i in merged_into:
            continue
        desc_low = str(r.get("description", "")).lower()
        score = sev_base.get(str(r.get("severity", "alta")), 40)
        detected_items: list[str] = list(cat_defaults.get(str(r.get("category", "")), []))
        matched_keywords: list[str] = []

        for item_key, rule in NLP_DEMAND_LEXICON.items():
            hits = [kw for kw in rule["keywords"] if kw in desc_low]
            if hits:
                matched_keywords.extend(hits[:2])
                score += int(rule["urgency_boost"])
                if item_key not in detected_items:
                    detected_items.append(item_key)

        # Bônus de confirmação múltipla (se houve relatos agrupados)
        cluster = next((c for c in duplicate_clusters if c["primary_report_id"] == r["id"]), None)
        if cluster:
            score += 10

        urgency = min(100, score)
        sid = r.get("sector_id") or "RS_PELOTAS_SR_001_SGB"
        extracted_demands_by_sector.setdefault(sid, {})
        for ik in detected_items:
            if ik in ITEM_WEIGHT_KG:
                qty = int(NLP_DEMAND_LEXICON.get(ik, {}).get("suggested_qty", 15))
                extracted_demands_by_sector[sid][ik] = extracted_demands_by_sector[sid].get(ik, 0) + qty

        triaged.append(
            {
                "report_id": r["id"],
                "sector_id": sid,
                "category": r.get("category"),
                "description": r.get("description"),
                "urgency_score": urgency,
                "detected_items": detected_items,
                "matched_keywords": sorted(set(matched_keywords)),
                "grouped_count": len(cluster["grouped_report_ids"]) if cluster else 1,
                "needs_rescue_boat": "resgate_fluvial" in detected_items or r.get("category") == "pessoa_ilhada",
            }
        )

    # Incorpora danos habitacionais registrados em campo como demanda de telhas/lonas e cestas
    for d in damages:
        if d.get("category") == "habitacao" and not d.get("merged_to_history"):
            sid = d.get("sector_id") or "RS_PELOTAS_SR_003_SGB"
            units = max(1, int(d.get("affected_units", 1)))
            extracted_demands_by_sector.setdefault(sid, {})
            extracted_demands_by_sector[sid]["lonas_telhas"] = (
                extracted_demands_by_sector[sid].get("lonas_telhas", 0) + min(120, units * 2)
            )

    triaged.sort(key=lambda x: -x["urgency_score"])
    return {
        "triaged_reports": triaged,
        "duplicate_clusters": duplicate_clusters,
        "duplicates_avoided": sum(len(c["grouped_report_ids"]) - 1 for c in duplicate_clusters),
        "extracted_demands_by_sector": extracted_demands_by_sector,
    }


def compute_prepositioning_windows(
    orchestrator: Any,
    *,
    hazard_mode: str,
    water_level_rel_m: float,
    rain_24h_mm: float,
    wind_sse_kmh: float,
    blocked_reports: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Camada 2 (Pré-Posicionamento Preditivo):
    Varre T+0h → T+72h para descobrir QUANDO cada comunidade perde acesso terrestre,
    alertando a Defesa Civil para antecipar caminhões antes do bloqueio da via.
    """
    from ..simulation.scenarios import run_monte_carlo_scenarios

    first_isolation: dict[str, int] = {}
    sector_names = {s["id"]: s["short_name"] for s in orchestrator.sectors}
    sector_names["ZONA_RURAL_COLONIA"] = "Zona Rural / Colônia Pelotense"

    for h in [0, 6, 12, 24, 36, 48, 72]:
        mc = run_monte_carlo_scenarios(
            orchestrator.sectors,
            hazard_mode=hazard_mode,
            water_level_rel_m=water_level_rel_m,
            rain_24h_mm=rain_24h_mm,
            wind_sse_kmh=wind_sse_kmh,
            horizon_hours=h,
            n_scenarios=30,
        )
        g = orchestrator.mobility_graph.evaluate(mc["sectors"], blocked_reports=blocked_reports)
        for nid in g["isolated_ids"]:
            if nid not in first_isolation:
                first_isolation[nid] = h

    windows: list[dict[str, Any]] = []
    for nid, cut_h in sorted(first_isolation.items(), key=lambda kv: kv[1]):
        if cut_h == 0:
            action = "Via já bloqueada agora — despachar apenas via modal fluvial (embarcação) ou desobstrução prévia."
            urgency = "critica"
        elif cut_h <= 12:
            action = f"Janela terrestre fecha em ~{cut_h}h! Antecipe caminhão com água, cestas e telhas IMEDIATAMENTE."
            urgency = "alta"
        else:
            action = f"Risco de corte viário em T+{cut_h}h — janela segura para pré-posicionar estoque terrestre antes da cheia."
            urgency = "media"
        windows.append(
            {
                "node_id": nid,
                "name": sector_names.get(nid, nid),
                "cut_horizon_hours": cut_h,
                "urgency": urgency,
                "recommendation": action,
            }
        )
    return windows[:6]


def _build_active_nx_graph(
    mobility_graph: Any, graph_summary: dict[str, Any]
) -> tuple[nx.Graph, dict[str, tuple[float, float]]]:
    g = nx.Graph()
    coords: dict[str, tuple[float, float]] = {}
    for nid, meta in mobility_graph.nodes.items():
        g.add_node(nid)
        coords[nid] = (float(meta["lat"]), float(meta["lon"]))
    for e in graph_summary.get("edges", []):
        if e["status"] == "blocked":
            continue
        w = float(e["length_km"]) * (2.2 if e["status"] == "degraded" else 1.0)
        g.add_edge(e["u"], e["v"], weight=w, name=e["name"])
    return g, coords


def _nearest_graph_node(lat: float, lon: float, coords: dict[str, tuple[float, float]]) -> str:
    best_id = "HUB_DEFESA_CIVIL"
    best_d = 1e9
    for nid, (nlat, nlon) in coords.items():
        d = _haversine_km(lat, lon, nlat, nlon)
        if d < best_d:
            best_d = d
            best_id = nid
    return best_id


def run_ai_logistics_plan(
    *,
    orchestrator: Any,
    sim_result: dict[str, Any],
    shelters: list[dict[str, Any]],
    reports: list[dict[str, Any]],
    damages: list[dict[str, Any]],
    fleet_cfg: dict[str, int] | None = None,
    inventory: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Pipeline completo de Logística & Despacho de Equipes com IA:
    1. Triagem NLP + deduplicação de relatos
    2. Janelas de pré-posicionamento preditivo
    3. Otimização Exata MILP (SciPy HiGHS) de pacotes × veículos
    4. Roteirização multi-parada (NetworkX) + XAI + Briefing WhatsApp/SMS.
    """
    stock = {k: dict(v) for k, v in (inventory or DEFAULT_HUB_INVENTORY).items()}
    fleet = _build_fleet_catalog(fleet_cfg)
    graph_summary = sim_result["mobility_graph"]
    isolated_set = set(graph_summary.get("isolated_ids", []))
    degraded_nodes = {d["id"] for d in graph_summary.get("degraded_access", [])}
    travel_costs = graph_summary.get("travel_costs_km", {})
    active_g, node_coords = _build_active_nx_graph(orchestrator.mobility_graph, graph_summary)

    # 1. Triagem NLP
    triage = triage_citizen_reports(reports, damages)

    # 2. Janelas de pré-posicionamento
    inp = sim_result["inputs"]
    prepos = compute_prepositioning_windows(
        orchestrator,
        hazard_mode=str(sim_result["sectors"][0]["hazard_type"]) if sim_result["sectors"] else "compound",
        water_level_rel_m=float(inp["water_level_rel_m"]),
        rain_24h_mm=float(inp["rain_24h_mm"]),
        wind_sse_kmh=float(inp["wind_sse_kmh"]),
        blocked_reports=reports,
    )

    # 3. Constrói pacotes de demanda candidatos (abrigos + setores críticos + demandas NLP)
    packages: list[dict[str, Any]] = []
    sector_by_id = {s["id"]: s for s in orchestrator.sectors}
    contract_by_id = {c["territory_id"]: c for c in sim_result["sectors"]}

    # 3a. Abrigos ativos (prioriza maior lotação)
    for sh in sorted(shelters, key=lambda x: -int(x.get("current_occupancy", 0)))[:5]:
        occ = int(sh.get("current_occupancy", 0))
        if occ <= 0:
            continue
        sh_lat, sh_lon = float(sh["lat"]), float(sh["lon"])
        gnode = _nearest_graph_node(sh_lat, sh_lon, node_coords)
        access = "isolated" if gnode in isolated_set else ("degraded" if gnode in degraded_nodes else "open")
        dist_km = travel_costs.get(gnode) or round(_haversine_km(-31.7654, -52.3376, sh_lat, sh_lon) * 1.25, 1)

        occ_ratio = occ / max(1, int(sh.get("capacity", 120)))
        base_prio = 65.0 + 30.0 * min(1.0, occ_ratio) + (15.0 if access == "isolated" else 0.0)

        for item_key, qty in [
            ("agua_potavel_l", min(1200, max(250, occ * 5))),
            ("cestas_basicas", min(60, max(10, round(occ / 3.5)))),
            ("colchoes_kits", min(45, max(8, round(occ / 4.0)))),
        ]:
            packages.append(
                {
                    "pkg_id": f"SH_{sh['id']}_{item_key}",
                    "destination_type": "abrigo",
                    "destination_id": str(sh["id"]),
                    "destination_name": sh["name"],
                    "graph_node": gnode,
                    "lat": sh_lat,
                    "lon": sh_lon,
                    "item_key": item_key,
                    "item_label": stock[item_key]["label"],
                    "unit": stock[item_key]["unit"],
                    "quantity": int(qty),
                    "weight_kg": round(qty * ITEM_WEIGHT_KG[item_key], 1),
                    "access_status": access,
                    "dist_km": float(dist_km),
                    "priority_value": round(base_prio, 1),
                    "xai_reasons": [
                        f"Abrigo com {occ}/{sh.get('capacity', 120)} acolhidos ({round(occ_ratio*100)}% lotação)",
                        "Acesso terrestre bloqueado → exige embarcação" if access == "isolated" else f"Acesso terrestre ({dist_km} km do Hub)",
                    ],
                }
            )

    # 3b. Setores críticos / isolados + demandas extraídas por NLP
    nlp_map = triage["extracted_demands_by_sector"]
    candidate_sectors = sorted(
        sim_result["sectors"],
        key=lambda c: (
            -(1 if c["territory_id"] in nlp_map else 0),
            -(1 if c["impact"]["is_isolated"] else 0),
            -c["impact"]["priority_score"],
        ),
    )[:7]

    for c in candidate_sectors:
        sid = c["territory_id"]
        s = sector_by_id[sid]
        is_iso = c["impact"]["is_isolated"]
        access = "isolated" if is_iso else ("degraded" if sid in degraded_nodes else "open")
        dist_km = travel_costs.get(sid) or round(_haversine_km(-31.7654, -52.3376, s["centroid"][0], s["centroid"][1]) * 1.3, 1)
        f_pct = round(c["hazard"]["scenario_inundation_frequency"] * 100)
        v_idx = c["vulnerability"]["social_index"]

        # Itens sugeridos pelo NLP ou por criticidade territorial
        sec_items = dict(nlp_map.get(sid, {}))
        if not sec_items and c["impact"]["priority"] in ("critical", "high"):
            sec_items = {"lonas_telhas": 30, "agua_potavel_l": 500}

        for item_key, qty in sec_items.items():
            if item_key not in ITEM_WEIGHT_KG or qty <= 0:
                continue
            nlp_boost = 28.0 if sid in nlp_map else 0.0
            iso_boost = 24.0 if is_iso else 0.0
            prio_val = 45.0 + 35.0 * c["impact"]["priority_score"] + nlp_boost + iso_boost
            reasons = [
                f"Frequência Monte Carlo F_i={f_pct}% · Vulnerabilidade V_i={v_idx:.2f}",
                "Demanda extraída por NLP de relato/vistoria recente" if sid in nlp_map else "Pré-posicionamento preventivo por criticidade SGB",
                "Comunidade isolada no grafo → modal fluvial obrigatório" if is_iso else f"Via terrestre ativa (~{dist_km} km)",
            ]
            packages.append(
                {
                    "pkg_id": f"SEC_{sid}_{item_key}",
                    "destination_type": "setor",
                    "destination_id": sid,
                    "destination_name": s["short_name"],
                    "graph_node": sid,
                    "lat": float(s["centroid"][0]),
                    "lon": float(s["centroid"][1]),
                    "item_key": item_key,
                    "item_label": stock[item_key]["label"],
                    "unit": stock[item_key]["unit"],
                    "quantity": int(qty),
                    "weight_kg": round(qty * ITEM_WEIGHT_KG[item_key], 1),
                    "access_status": access,
                    "dist_km": float(dist_km),
                    "priority_value": round(prio_val, 1),
                    "xai_reasons": reasons,
                }
            )

    # 4. SOLVER EXATO MILP (SciPy HiGHS):
    # Variável binária x_{p, v} ∈ {0, 1}: pacote p é alocado ao veículo v.
    # Maximiza sum((priority_value_p - travel_penalty) * x_{p,v})
    # Sujeito a:
    #   (1) cada pacote é entregue no máximo uma vez: sum_v x_{p,v} <= 1
    #   (2) capacidade de carga de cada veículo v: sum_p weight_p * x_{p,v} <= capacity_kg_v
    #   (3) limite de estoque de cada item k: sum_{p: item=k, v} qty_p * x_{p,v} <= stock_k
    #   (4) compatibilidade modal (x_{p,v} = 0 se access_status_p not in allowed_access_v)
    n_p = len(packages)
    n_v = len(fleet)
    assigned_by_vehicle: dict[str, list[dict[str, Any]]] = {v["id"]: [] for v in fleet}
    unassigned_packages: list[dict[str, Any]] = []
    solver_status = "empty"

    if n_p > 0 and n_v > 0:
        n_vars = n_p * n_v
        c_obj = np.zeros(n_vars, dtype=float)
        ub = np.ones(n_vars, dtype=float)

        for p_idx, pkg in enumerate(packages):
            for v_idx, veh in enumerate(fleet):
                var_i = p_idx * n_v + v_idx
                # Bloqueia modais incompatíveis (ex.: caminhão em comunidade isolada!)
                if pkg["access_status"] not in veh["allowed_access"]:
                    ub[var_i] = 0.0
                    continue
                if pkg["weight_kg"] > veh["capacity_kg"]:
                    ub[var_i] = 0.0
                    continue

                # Penaliza uso de barco quando via terrestre está aberta (reserva barco para ilhados!)
                modal_penalty = 0.0
                if veh["kind"] == "boat" and pkg["access_status"] != "isolated":
                    modal_penalty = 22.0
                # Bônus de afinidade: pick-up 4x4 para telhas/setores; caminhão para grandes cargas
                affinity = 6.0 if (veh["kind"] == "pickup_4x4" and pkg["item_key"] == "lonas_telhas") else 0.0
                if veh["kind"] == "truck" and pkg["weight_kg"] >= 500:
                    affinity += 5.0

                utility = pkg["priority_value"] + affinity - modal_penalty - 0.65 * pkg["dist_km"]
                c_obj[var_i] = -max(1.0, utility)  # milp minimiza c^T x

        rows_A = []
        upper_b = []

        # (1) Cada pacote no máximo 1 vez
        for p_idx in range(n_p):
            row = np.zeros(n_vars, dtype=float)
            row[p_idx * n_v : (p_idx + 1) * n_v] = 1.0
            rows_A.append(row)
            upper_b.append(1.0)

        # (2) Capacidade de peso de cada veículo
        for v_idx, veh in enumerate(fleet):
            row = np.zeros(n_vars, dtype=float)
            for p_idx, pkg in enumerate(packages):
                row[p_idx * n_v + v_idx] = pkg["weight_kg"]
            rows_A.append(row)
            upper_b.append(float(veh["capacity_kg"]))

        # (3) Limite de estoque por item
        for item_key, st_meta in stock.items():
            row = np.zeros(n_vars, dtype=float)
            has_any = False
            for p_idx, pkg in enumerate(packages):
                if pkg["item_key"] == item_key:
                    has_any = True
                    row[p_idx * n_v : (p_idx + 1) * n_v] = float(pkg["quantity"])
            if has_any:
                rows_A.append(row)
                upper_b.append(float(st_meta["available"]))

        A_mat = np.vstack(rows_A)
        constraints = LinearConstraint(A_mat, -np.inf, np.array(upper_b, dtype=float))
        integrality = np.ones(n_vars, dtype=int)
        bounds = Bounds(np.zeros(n_vars, dtype=float), ub)

        res = milp(c=c_obj, integrality=integrality, bounds=bounds, constraints=constraints)
        solver_status = "optimal" if res.success else f"status_{res.status}"

        chosen_pkgs = set()
        if res.x is not None:
            for p_idx, pkg in enumerate(packages):
                for v_idx, veh in enumerate(fleet):
                    if res.x[p_idx * n_v + v_idx] > 0.5:
                        assigned_by_vehicle[veh["id"]].append(pkg)
                        chosen_pkgs.add(p_idx)
                        break

        for p_idx, pkg in enumerate(packages):
            if p_idx not in chosen_pkgs:
                reason = (
                    "Comunidade isolada sem embarcação disponível/capacidade suficiente"
                    if pkg["access_status"] == "isolated"
                    else "Capacidade de frota ou estoque atingida — agendado para 2ª onda"
                )
                unassigned_packages.append({**pkg, "unassigned_reason": reason})

    # 5. Roteirização multi-parada por veículo + XAI + Briefing WhatsApp/SMS
    hub_lat, hub_lon = CORE_NODES["HUB_DEFESA_CIVIL"]["lat"], CORE_NODES["HUB_DEFESA_CIVIL"]["lon"]
    vehicle_plans: list[dict[str, Any]] = []
    allocated_by_item = {k: 0 for k in stock}

    for veh in fleet:
        pkgs = assigned_by_vehicle[veh["id"]]
        if not pkgs:
            continue

        # Agrupa itens para o mesmo destino em uma única parada
        stops_map: dict[str, dict[str, Any]] = {}
        for pkg in pkgs:
            allocated_by_item[pkg["item_key"]] += int(pkg["quantity"])
            dk = f"{pkg['destination_type']}_{pkg['destination_id']}"
            if dk not in stops_map:
                stops_map[dk] = {
                    "destination_type": pkg["destination_type"],
                    "destination_id": pkg["destination_id"],
                    "destination_name": pkg["destination_name"],
                    "graph_node": pkg["graph_node"],
                    "lat": pkg["lat"],
                    "lon": pkg["lon"],
                    "access_status": pkg["access_status"],
                    "items": [],
                    "total_weight_kg": 0.0,
                    "max_priority": pkg["priority_value"],
                    "xai_reasons": list(pkg["xai_reasons"]),
                }
            stops_map[dk]["items"].append(
                {"item_key": pkg["item_key"], "item_label": pkg["item_label"], "quantity": pkg["quantity"], "unit": pkg["unit"]}
            )
            stops_map[dk]["total_weight_kg"] = round(stops_map[dk]["total_weight_kg"] + pkg["weight_kg"], 1)
            stops_map[dk]["max_priority"] = max(stops_map[dk]["max_priority"], pkg["priority_value"])

        # Ordena paradas por vizinho mais próximo + prioridade (VRP guloso sobre grafo ativo)
        remaining_stops = list(stops_map.values())
        ordered_stops: list[dict[str, Any]] = []
        route_coords: list[list[float]] = [[hub_lat, hub_lon]]
        cur_node = "HUB_DEFESA_CIVIL"
        cur_lat, cur_lon = hub_lat, hub_lon
        total_km = 0.0

        while remaining_stops:
            best_idx = 0
            best_score = 1e9
            for idx_s, st in enumerate(remaining_stops):
                if veh["kind"] == "boat":
                    d = _haversine_km(cur_lat, cur_lon, st["lat"], st["lon"]) * 1.15
                else:
                    try:
                        d = float(nx.shortest_path_length(active_g, cur_node, st["graph_node"], weight="weight"))
                    except Exception:
                        d = _haversine_km(cur_lat, cur_lon, st["lat"], st["lon"]) * 1.35
                # Prioriza paradas mais urgentes sem dar voltas desnecessárias
                sc = d - st["max_priority"] * 0.06
                if sc < best_score:
                    best_score = sc
                    best_idx = idx_s

            nxt = remaining_stops.pop(best_idx)
            if veh["kind"] == "boat":
                leg_km = _haversine_km(cur_lat, cur_lon, nxt["lat"], nxt["lon"]) * 1.18
                # Rota fluvial passa pelo canal/orla (ponto intermediário na Lagoa/Canal)
                mid_lat = (cur_lat + nxt["lat"]) / 2.0 + 0.008
                mid_lon = max(cur_lon, nxt["lon"]) + 0.015
                route_coords.append([round(mid_lat, 5), round(mid_lon, 5)])
                route_coords.append([round(nxt["lat"], 5), round(nxt["lon"], 5)])
            else:
                try:
                    path_nodes = nx.shortest_path(active_g, cur_node, nxt["graph_node"], weight="weight")
                    leg_km = float(nx.shortest_path_length(active_g, cur_node, nxt["graph_node"], weight="weight"))
                    for pn in path_nodes[1:]:
                        plat, plon = node_coords[pn]
                        route_coords.append([round(plat, 5), round(plon, 5)])
                except Exception:
                    leg_km = _haversine_km(cur_lat, cur_lon, nxt["lat"], nxt["lon"]) * 1.3
                route_coords.append([round(nxt["lat"], 5), round(nxt["lon"], 5)])

            total_km += leg_km
            nxt["stop_order"] = len(ordered_stops) + 1
            nxt["leg_km"] = round(leg_km, 1)
            ordered_stops.append(nxt)
            cur_node = nxt["graph_node"]
            cur_lat, cur_lon = nxt["lat"], nxt["lon"]

        total_weight = round(sum(s["total_weight_kg"] for s in ordered_stops), 1)
        load_pct = round(min(100.0, (total_weight / veh["capacity_kg"]) * 100.0), 1)
        eta_min = int(round((total_km / veh["speed_kmh"]) * 60.0 + len(ordered_stops) * 12))

        # Briefing pronto para WhatsApp/SMS da equipe
        stop_lines = "\n".join(
            f"{st['stop_order']}. {st['destination_name']} — "
            + ", ".join(f"{it['quantity']} {it['unit']} de {it['item_label']}" for it in st["items"])
            for st in ordered_stops
        )
        briefing_text = (
            f"🚚 *NEXO DESPACHO — {veh['name']}*\n"
            f"Modal: {veh['modal']} | Carga: {total_weight:.0f} kg ({load_pct}%) | ~{total_km:.1f} km (~{eta_min} min)\n\n"
            f"*Roteiro Ordenado:*\n{stop_lines}\n\n"
            f"⚠️ Confirme coleta e entrega no Mobile PWA (/mobile/) — funciona offline."
        )
        wa_link = f"https://wa.me/?text={urllib.parse.quote(briefing_text, safe='')}"
        sms_link = f"sms:?body={urllib.parse.quote(briefing_text[:290], safe='')}"

        vehicle_plans.append(
            {
                "vehicle_id": veh["id"],
                "vehicle_name": veh["name"],
                "vehicle_kind": veh["kind"],
                "modal": veh["modal"],
                "color": veh["color"],
                "capacity_kg": veh["capacity_kg"],
                "total_weight_kg": total_weight,
                "load_pct": load_pct,
                "total_km": round(total_km, 1),
                "eta_minutes": eta_min,
                "stops": ordered_stops,
                "route_coords": route_coords,
                "briefing_text": briefing_text,
                "whatsapp_link": wa_link,
                "sms_link": sms_link,
            }
        )

    stock_summary = [
        {
            "item_key": k,
            "label": v["label"],
            "unit": v["unit"],
            "initial": int(v["available"]),
            "allocated": allocated_by_item[k],
            "remaining": int(v["available"]) - allocated_by_item[k],
        }
        for k, v in stock.items()
    ]

    return {
        "solver": "SciPy HiGHS MILP + scikit-learn TF-IDF + NetworkX VRP",
        "solver_status": solver_status,
        "fleet_used": len(vehicle_plans),
        "fleet_total": len(fleet),
        "total_stops": sum(len(vp["stops"]) for vp in vehicle_plans),
        "total_weight_kg": round(sum(vp["total_weight_kg"] for vp in vehicle_plans), 1),
        "triage": triage,
        "prepositioning_windows": prepos,
        "vehicle_plans": vehicle_plans,
        "unassigned_packages": unassigned_packages[:8],
        "stock_summary": stock_summary,
        "caveat": (
            "Plano gerado por otimização matemática (MILP) + NLP local sobre cenário simulado e relatos; "
            "exige revisão humana da Defesa Civil e verificação de campo das rotas antes do deslocamento."
        ),
    }
