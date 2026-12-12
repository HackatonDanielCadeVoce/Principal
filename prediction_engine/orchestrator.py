"""
Orquestrador do Motor de Inteligência Territorial NEXO (Seção 13 & 15).

Executa modelos aplicáveis, simula incerteza Monte Carlo, calcula vulnerabilidade social,
avalia isolamento viário em grafo NetworkX, sugere alocação logística e gera sugestões de
alertas preventivos para revisão humana pela Defesa Civil.
"""

from __future__ import annotations

from typing import Any

from .contracts import build_output_contract, utc_now_iso
from .impact.logistics import optimize_resource_allocation
from .impact.mobility_graph import PelotasMobilityGraph
from .impact.vulnerability import compute_sector_vulnerability, compute_territory_priority
from .models.flood import ConnectedFloodModel, DroughtIndicatorModel, UrbanPluvialModel
from .quality import assess_input_quality
from .simulation.scenarios import run_monte_carlo_scenarios

HORIZONS = [0, 6, 12, 24, 36, 48, 72]


class TerritorialOrchestrator:
    def __init__(self, sectors: list[dict[str, Any]]) -> None:
        self.sectors = sectors
        self.max_people = max((int(s.get("people_estimated", 0)) for s in sectors), default=15020)
        self.connected_flood = ConnectedFloodModel()
        self.urban_pluvial = UrbanPluvialModel()
        self.drought_model = DroughtIndicatorModel()
        self.mobility_graph = PelotasMobilityGraph(sectors)

    def run(
        self,
        *,
        hazard_mode: str = "compound",
        water_level_rel_m: float = 1.2,
        rain_24h_mm: float = 85.0,
        wind_sse_kmh: float = 45.0,
        balance_90d_mm: float = -40.0,
        horizon_hours: int = 24,
        n_scenarios: int = 60,
        shelters: list[dict[str, Any]] | None = None,
        blocked_reports: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        features = {
            "water_level_rel_m": water_level_rel_m,
            "rain_24h_mm": rain_24h_mm,
            "wind_sse_kmh": wind_sse_kmh,
            "balance_90d_mm": balance_90d_mm,
            "dem_anadem_loaded": False,
            "hidrosens_datum_verified": False,
            "sanep_drainage_loaded": False,
        }
        quality = assess_input_quality(features, ["water_level_rel_m", "rain_24h_mm", "wind_sse_kmh"])

        # 1. Modelos físicos simplificados (Seções 6, 7 e seca)
        flood_res = self.connected_flood.predict(features, horizon_hours, hazard_mode=hazard_mode)
        pluvial_res = self.urban_pluvial.predict(features, horizon_hours)
        drought_res = self.drought_model.predict(features, horizon_hours=720)

        # 2. Monte Carlo no horizonte atual + trajetória completa T+0h..T+72h
        mc_now = run_monte_carlo_scenarios(
            self.sectors,
            hazard_mode=hazard_mode,
            water_level_rel_m=water_level_rel_m,
            rain_24h_mm=rain_24h_mm,
            wind_sse_kmh=wind_sse_kmh,
            horizon_hours=horizon_hours,
            n_scenarios=n_scenarios,
        )

        trajectory = []
        for h in HORIZONS:
            mc_h = (
                mc_now
                if h == horizon_hours
                else run_monte_carlo_scenarios(
                    self.sectors,
                    hazard_mode=hazard_mode,
                    water_level_rel_m=water_level_rel_m,
                    rain_24h_mm=rain_24h_mm,
                    wind_sse_kmh=wind_sse_kmh,
                    horizon_hours=h,
                    n_scenarios=max(30, n_scenarios // 2),
                )
            )
            alert_or_crit = sum(
                1 for st in mc_h["sectors"].values() if st["status"] in ("alerta", "critico")
            )
            trajectory.append(
                {
                    "horizon_hours": h,
                    "label": f"T+{h}h",
                    "exposed_p10": mc_h["total_exposed_p10"],
                    "exposed_p50": mc_h["total_exposed_p50"],
                    "exposed_p90": mc_h["total_exposed_p90"],
                    "alert_sectors": alert_or_crit,
                }
            )

        # 3. Grafo viário e isolamento de comunidades (NetworkX)
        graph_res = self.mobility_graph.evaluate(mc_now["sectors"], blocked_reports=blocked_reports)
        isolated_ids = set(graph_res["isolated_ids"])

        # 4. Contratos canônicos por setor (Seção 12) + Vulnerabilidade Social (Seção 10)
        sector_contracts: list[dict[str, Any]] = []
        for s in self.sectors:
            sid = s["id"]
            st = mc_now["sectors"][sid]
            vul = compute_sector_vulnerability(s, max_people=self.max_people)
            priority, priority_score = compute_territory_priority(
                scenario_frequency=st["scenario_inundation_frequency"],
                social_index=vul["social_index"],
                exposed_people=st["exposed_p50"],
                is_isolated=(sid in isolated_ids),
            )
            contract = build_output_contract(
                territory_id=sid,
                hazard_type=hazard_mode,
                model_id=f"nexo_{hazard_mode}_mc",
                model_version="0.2.0-experimental",
                horizon_hours=horizon_hours,
                scenario_inundation_frequency=st["scenario_inundation_frequency"],
                estimated_depth_m=st["depth_m_p50"] if st["depth_m_p50"] > 0 else None,
                exposure_population=st["exposed_p50"],
                exposure_dwellings=round(st["exposed_p50"] / 4) if st["exposed_p50"] > 0 else 0,
                critical_facilities=1 if sid in ("RS_PELOTAS_SR_006_SGB", "RS_PELOTAS_SR_010_SGB", "RS_PELOTAS_SR_001_SGB") else 0,
                social_index=vul["social_index"],
                priority=priority,
                data_completeness=quality["completeness"],
                quality_flags=quality["flags"],
                status="simulated",
            )
            contract["short_name"] = s["short_name"]
            contract["monte_carlo"] = st
            contract["vulnerability_detail"] = vul
            contract["impact"]["priority_score"] = priority_score
            contract["impact"]["is_isolated"] = sid in isolated_ids
            sector_contracts.append(contract)

        sector_contracts.sort(key=lambda c: (-c["impact"]["priority_score"], -c["exposure"]["population"]))

        # 5. Otimização logística preventiva/resposta
        logistics_plan = optimize_resource_allocation(
            shelters=shelters or [],
            sector_results=sector_contracts,
            graph_summary=graph_res,
        )

        # 6. Sugestão de alerta preventivo (exige revisão/aprovação humana!)
        crit_sectors = [c for c in sector_contracts if c["impact"]["priority"] in ("critical", "high")]
        alert_suggestion = None
        if crit_sectors:
            top_names = ", ".join(c["short_name"] for c in crit_sectors[:4])
            sev = "emergencia" if any(c["impact"]["priority"] == "critical" for c in crit_sectors) else "alerta"
            alert_suggestion = {
                "phase": "antes" if horizon_hours >= 12 else "durante",
                "severity": sev,
                "hazard_type": hazard_mode,
                "target_sectors": [c["territory_id"] for c in crit_sectors[:6]],
                "title": f"Sugestão NEXO ({sev.upper()}) — Risco simulado em T+{horizon_hours}h",
                "message_pop": (
                    f"[SUGESTÃO DEFESA CIVIL PELOTAS] Atenção para possível elevação de água/alagamento "
                    f"nas próximas {horizon_hours}h em: {top_names}. "
                    f"Proteja documentos/medicamentos, evite áreas alagadas e acompanhe canais oficiais."
                ),
                "message_ops": (
                    f"Cenário {hazard_mode} (T+{horizon_hours}h): {len(crit_sectors)} setor(es) prioritário(s), "
                    f"exposição p50 ~{mc_now['total_exposed_p50']} pessoas (p10–p90: {mc_now['total_exposed_p10']}–{mc_now['total_exposed_p90']}), "
                    f"{len(graph_res['isolated_communities'])} comunidade(s) com risco de isolamento. Revisão humana obrigatória."
                ),
                "requires_human_approval": True,
            }

        return {
            "issued_at": utc_now_iso(),
            "municipality_id": "4314407",
            "inputs": features,
            "quality": quality,
            "models": {
                "connected_flood": flood_res,
                "urban_pluvial": pluvial_res,
                "drought": drought_res,
            },
            "uncertainty": {
                "n_scenarios": mc_now["n_scenarios"],
                "horizon_hours": horizon_hours,
                "horizon_spread_pct": mc_now["horizon_spread_pct"],
                "empirical_basis": mc_now["empirical_basis"],
                "total_exposed_p10": mc_now["total_exposed_p10"],
                "total_exposed_p50": mc_now["total_exposed_p50"],
                "total_exposed_p90": mc_now["total_exposed_p90"],
                "total_expected_exposure": mc_now["total_expected_exposure"],
                "trajectory": trajectory,
            },
            "sectors": sector_contracts,
            "mobility_graph": graph_res,
            "logistics_preview": logistics_plan,
            "alert_suggestion": alert_suggestion,
            "status": "simulated",
        }
