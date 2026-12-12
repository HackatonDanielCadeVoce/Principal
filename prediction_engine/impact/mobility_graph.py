"""
Análise de mobilidade, conectividade viária e isolamento de comunidades em Pelotas
utilizando NetworkX (Seção 10 de NEXO_motor_preditivo.md).

IMPORTANTE: Rotas e status viários simulados apoiam priorização preventiva e
NÃO substituem verificação de campo como rotas seguras oficiais.
"""

from __future__ import annotations

import math
from typing import Any

import networkx as nx


# Nós estruturantes da malha de Pelotas (hubs de saúde/Defesa Civil, 11 setores SGB e corredores)
CORE_NODES: dict[str, dict[str, Any]] = {
    "HUB_DEFESA_CIVIL": {
        "name": "Hub Central Defesa Civil / Prefeitura (Centro)",
        "kind": "hub",
        "lat": -31.7654,
        "lon": -52.3376,
    },
    "HOSP_PS_HE": {
        "name": "Pronto Socorro Municipal / HE-UFPel",
        "kind": "hospital",
        "lat": -31.7689,
        "lon": -52.3458,
    },
    "UPA_AREAL": {
        "name": "UPA Areal / Corredor Av. Domingos de Almeida",
        "kind": "hospital",
        "lat": -31.7568,
        "lon": -52.3095,
    },
    "HUB_TRES_VENDAS": {
        "name": "Entroncamento Av. Fernando Osório (Três Vendas)",
        "kind": "corridor",
        "lat": -31.7240,
        "lon": -52.3360,
    },
    "PONTE_ARROIO_PELOTAS": {
        "name": "Ponte sobre Arroio Pelotas (Av. Adolfo Fetter)",
        "kind": "bridge",
        "lat": -31.7582,
        "lon": -52.2785,
    },
    "ZONA_RURAL_COLONIA": {
        "name": "Zona Rural / Colônia Pelotense (UBS Gruppelli)",
        "kind": "community",
        "lat": -31.6050,
        "lon": -52.4250,
    },
}

# Arestas representando corredores reais de acesso entre hubs, setores SGB e comunidades
# Cada aresta indica quais setores SGB (ou relatos de via bloqueada) podem interrompê-la.
ROAD_EDGES: list[dict[str, Any]] = [
    {
        "id": "E_CENTRO_HOSP",
        "u": "HUB_DEFESA_CIVIL",
        "v": "HOSP_PS_HE",
        "name": "Av. Bento Gonçalves / Centro",
        "length_km": 1.1,
        "affected_by_sectors": [],
        "critical_threshold": 0.95,
    },
    {
        "id": "E_CENTRO_SR001",
        "u": "HUB_DEFESA_CIVIL",
        "v": "RS_PELOTAS_SR_001_SGB",
        "name": "Rua João Manoel / Acesso Sul Centro",
        "length_km": 1.9,
        "affected_by_sectors": ["RS_PELOTAS_SR_001_SGB"],
        "critical_threshold": 0.72,
    },
    {
        "id": "E_HOSP_SR002",
        "u": "HOSP_PS_HE",
        "v": "RS_PELOTAS_SR_002_SGB",
        "name": "Rua Afonso Arinos / Fragata-Centro",
        "length_km": 1.6,
        "affected_by_sectors": ["RS_PELOTAS_SR_002_SGB"],
        "critical_threshold": 0.72,
    },
    {
        "id": "E_SR001_SR011",
        "u": "RS_PELOTAS_SR_001_SGB",
        "v": "RS_PELOTAS_SR_011_SGB",
        "name": "Eixo Porto / Canal São Gonçalo",
        "length_km": 1.4,
        "affected_by_sectors": ["RS_PELOTAS_SR_011_SGB", "RS_PELOTAS_SR_001_SGB"],
        "critical_threshold": 0.70,
    },
    {
        "id": "E_CENTRO_SR011",
        "u": "HUB_DEFESA_CIVIL",
        "v": "RS_PELOTAS_SR_011_SGB",
        "name": "Rua Gomes Carneiro / Bairro Porto",
        "length_km": 2.1,
        "affected_by_sectors": ["RS_PELOTAS_SR_011_SGB"],
        "critical_threshold": 0.74,
    },
    {
        "id": "E_HOSP_SR004",
        "u": "HOSP_PS_HE",
        "v": "RS_PELOTAS_SR_004_SGB",
        "name": "Acesso Colina do Sol (Rua José Bertaso)",
        "length_km": 2.0,
        "affected_by_sectors": ["RS_PELOTAS_SR_004_SGB"],
        "critical_threshold": 0.68,
    },
    {
        "id": "E_SR004_SR003",
        "u": "RS_PELOTAS_SR_004_SGB",
        "v": "RS_PELOTAS_SR_003_SGB",
        "name": "Corredor Av. Duque de Caxias / Cohab Guabiroba",
        "length_km": 1.5,
        "affected_by_sectors": ["RS_PELOTAS_SR_003_SGB"],
        "critical_threshold": 0.72,
    },
    {
        "id": "E_HOSP_SR003",
        "u": "HOSP_PS_HE",
        "v": "RS_PELOTAS_SR_003_SGB",
        "name": "Av. Duque de Caxias (Acesso Principal Fragata)",
        "length_km": 2.8,
        "affected_by_sectors": ["RS_PELOTAS_SR_003_SGB"],
        "critical_threshold": 0.76,
    },
    {
        "id": "E_CENTRO_UPA",
        "u": "HUB_DEFESA_CIVIL",
        "v": "UPA_AREAL",
        "name": "Av. Domingos de Almeida (Areal)",
        "length_km": 3.1,
        "affected_by_sectors": [],
        "critical_threshold": 0.95,
    },
    {
        "id": "E_UPA_SR005",
        "u": "UPA_AREAL",
        "v": "RS_PELOTAS_SR_005_SGB",
        "name": "Estrada do Engenho (Balsa / Vila da Palha / São Gonçalo)",
        "length_km": 2.2,
        "affected_by_sectors": ["RS_PELOTAS_SR_005_SGB"],
        "critical_threshold": 0.64,
    },
    {
        "id": "E_UPA_PONTE",
        "u": "UPA_AREAL",
        "v": "PONTE_ARROIO_PELOTAS",
        "name": "Av. Ferreira Viana / Acesso Ponte Arroio Pelotas",
        "length_km": 3.4,
        "affected_by_sectors": ["RS_PELOTAS_SR_005_SGB"],
        "critical_threshold": 0.78,
    },
    {
        "id": "E_PONTE_SR006",
        "u": "PONTE_ARROIO_PELOTAS",
        "v": "RS_PELOTAS_SR_006_SGB",
        "name": "Av. Adolfo Fetter (Único eixo urbano ao Laranjal)",
        "length_km": 4.9,
        "affected_by_sectors": ["RS_PELOTAS_SR_006_SGB"],
        "critical_threshold": 0.66,
    },
    {
        "id": "E_SR006_SR010",
        "u": "RS_PELOTAS_SR_006_SGB",
        "v": "RS_PELOTAS_SR_010_SGB",
        "name": "Estrada da Colônia Z3 (Acesso litorâneo único)",
        "length_km": 10.6,
        "affected_by_sectors": ["RS_PELOTAS_SR_010_SGB", "RS_PELOTAS_SR_006_SGB"],
        "critical_threshold": 0.56,
    },
    {
        "id": "E_CENTRO_TV",
        "u": "HUB_DEFESA_CIVIL",
        "v": "HUB_TRES_VENDAS",
        "name": "Av. Fernando Osório (Eixo Norte)",
        "length_km": 4.7,
        "affected_by_sectors": [],
        "critical_threshold": 0.95,
    },
    {
        "id": "E_TV_SR008",
        "u": "HUB_TRES_VENDAS",
        "v": "RS_PELOTAS_SR_008_SGB",
        "name": "Acesso Três Vendas (Rua Um / Afluentes)",
        "length_km": 3.6,
        "affected_by_sectors": ["RS_PELOTAS_SR_008_SGB"],
        "critical_threshold": 0.68,
    },
    {
        "id": "E_TV_SR007",
        "u": "HUB_TRES_VENDAS",
        "v": "RS_PELOTAS_SR_007_SGB",
        "name": "Acesso Sítio Floresta (Rua Abrilino F. Cardoso)",
        "length_km": 4.3,
        "affected_by_sectors": ["RS_PELOTAS_SR_007_SGB"],
        "critical_threshold": 0.68,
    },
    {
        "id": "E_TV_SR009",
        "u": "HUB_TRES_VENDAS",
        "v": "RS_PELOTAS_SR_009_SGB",
        "name": "BR-116 / Acesso Vila Princesa",
        "length_km": 8.1,
        "affected_by_sectors": ["RS_PELOTAS_SR_009_SGB"],
        "critical_threshold": 0.72,
    },
    {
        "id": "E_SR009_RURAL",
        "u": "RS_PELOTAS_SR_009_SGB",
        "v": "ZONA_RURAL_COLONIA",
        "name": "Estradas Vicinais / Pontes Zona Rural (Colônia)",
        "length_km": 11.4,
        "affected_by_sectors": ["RS_PELOTAS_SR_009_SGB", "RS_PELOTAS_SR_007_SGB"],
        "critical_threshold": 0.65,
    },
]


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


class PelotasMobilityGraph:
    def __init__(self, sectors: list[dict[str, Any]]) -> None:
        self.nodes: dict[str, dict[str, Any]] = dict(CORE_NODES)
        for s in sectors:
            self.nodes[s["id"]] = {
                "name": s["short_name"],
                "kind": "sector",
                "lat": float(s["centroid"][0]),
                "lon": float(s["centroid"][1]),
                "people_estimated": int(s.get("people_estimated", 0)),
            }

    def evaluate(
        self,
        sector_mc: dict[str, dict[str, Any]],
        blocked_reports: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """
        Avalia conectividade do grafo viário sob o cenário atual + relatos verificados
        de 'via_bloqueada' enviados pela população.
        """
        blocked_reports = blocked_reports or []
        g_base = nx.Graph()
        g_active = nx.Graph()

        for nid, meta in self.nodes.items():
            g_base.add_node(nid, **meta)
            g_active.add_node(nid, **meta)

        edges_out: list[dict[str, Any]] = []
        blocked_edges: list[dict[str, Any]] = []
        degraded_edges: list[dict[str, Any]] = []

        for e in ROAD_EDGES:
            u, v = e["u"], e["v"]
            if u not in self.nodes or v not in self.nodes:
                continue
            nu, nv = self.nodes[u], self.nodes[v]
            base_cost = float(e["length_km"])
            g_base.add_edge(u, v, weight=base_cost, id=e["id"])

            # Máxima severidade entre os setores que interceptam a via
            max_idx = 0.0
            for sid in e["affected_by_sectors"]:
                if sid in sector_mc:
                    max_idx = max(max_idx, float(sector_mc[sid].get("median_index", 0.0)))

            # Relato verificado de via bloqueada próximo ao ponto médio da aresta
            mid_lat = (nu["lat"] + nv["lat"]) / 2.0
            mid_lon = (nu["lon"] + nv["lon"]) / 2.0
            citizen_blocked = False
            for rep in blocked_reports:
                if rep.get("category") == "via_bloqueada" and rep.get("status") in ("novo", "verificado"):
                    d_km = _haversine_km(mid_lat, mid_lon, float(rep["lat"]), float(rep["lon"]))
                    if d_km <= 2.2 or rep.get("sector_id") in e["affected_by_sectors"]:
                        citizen_blocked = True
                        break

            crit = float(e["critical_threshold"])
            if citizen_blocked or max_idx >= crit:
                status = "blocked"
                reason = "Relato de via bloqueada" if citizen_blocked else "Alagamento/inundação crítica simulada"
                blocked_edges.append({"id": e["id"], "name": e["name"], "reason": reason})
            elif max_idx >= crit * 0.62:
                status = "degraded"
                penalty = 2.4
                g_active.add_edge(u, v, weight=round(base_cost * penalty, 2), id=e["id"])
                degraded_edges.append({"id": e["id"], "name": e["name"], "delay_factor": penalty})
            else:
                status = "open"
                g_active.add_edge(u, v, weight=base_cost, id=e["id"])

            edges_out.append(
                {
                    "id": e["id"],
                    "name": e["name"],
                    "u": u,
                    "v": v,
                    "status": status,
                    "length_km": base_cost,
                    "coords": [[nu["lat"], nu["lon"]], [nv["lat"], nv["lon"]]],
                }
            )

        # Verifica acessibilidade a partir do Hub Central e Hospitais
        isolated_nodes: list[dict[str, Any]] = []
        degraded_access: list[dict[str, Any]] = []
        travel_costs_km: dict[str, float | None] = {}

        for nid, meta in self.nodes.items():
            if meta["kind"] not in ("sector", "community"):
                continue
            try:
                base_dist = nx.shortest_path_length(g_base, "HUB_DEFESA_CIVIL", nid, weight="weight")
            except nx.NetworkXNoPath:
                base_dist = None

            try:
                act_dist = nx.shortest_path_length(g_active, "HUB_DEFESA_CIVIL", nid, weight="weight")
                travel_costs_km[nid] = round(float(act_dist), 2)
                if base_dist and act_dist > base_dist * 1.25:
                    degraded_access.append(
                        {
                            "id": nid,
                            "name": meta["name"],
                            "base_km": round(float(base_dist), 2),
                            "effective_km": round(float(act_dist), 2),
                        }
                    )
            except nx.NetworkXNoPath:
                travel_costs_km[nid] = None
                isolated_nodes.append(
                    {
                        "id": nid,
                        "name": meta["name"],
                        "people_estimated": int(meta.get("people_estimated", 0)),
                    }
                )

        # Pontos de articulação (gargalos estruturais na malha base)
        articulation_ids = list(nx.articulation_points(g_base))
        bottlenecks = [self.nodes[nid]["name"] for nid in articulation_ids if nid in self.nodes]

        return {
            "isolated_communities": isolated_nodes,
            "isolated_ids": [n["id"] for n in isolated_nodes],
            "degraded_access": degraded_access,
            "blocked_edges": blocked_edges,
            "degraded_edges": degraded_edges,
            "structural_bottlenecks": bottlenecks[:6],
            "travel_costs_km": travel_costs_km,
            "edges": edges_out,
            "disclaimer": "Grafo viário simulado para análise preventiva de isolamento; não trata rotas como seguras sem verificação de campo.",
        }
