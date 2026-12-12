"""
API REST FastAPI + Uvicorn do Ecossistema NEXO (Pelotas / RS).

Expõe:
- Sistema Web Gestor / Defesa Civil (/)
- Interface Mobile PWA Offline-First (/mobile/)
- Documentação OpenAPI interativa (/docs)
- Endpoints REST (/api/*) integrados ao Motor de Inteligência Territorial e SQLite.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from prediction_engine import TerritorialOrchestrator
from prediction_engine.impact.logistics_ai import run_ai_logistics_plan

from .db import DEFAULT_DB_PATH, MunicipalDB, utc_now
from .schemas import (
    AILogisticsApproveRequest,
    AILogisticsPlanRequest,
    AlertApprove,
    AlertCreate,
    BatchAdvance,
    BatchCreate,
    DamageCreate,
    LogisticsOptimizeRequest,
    MissionCreate,
    MissionUpdate,
    OfflineSyncPayload,
    ReportCreate,
    ReportUpdate,
    ShelterUpdate,
    SimulationRequest,
)

ROOT = Path(__file__).resolve().parent.parent
DASH_DIR = ROOT / "dashboard"


def create_app(db_path: Path | str = DEFAULT_DB_PATH) -> FastAPI:
    db = MunicipalDB(db_path=db_path)
    orchestrator = TerritorialOrchestrator(db.bundle["sgb_sectors"]["items"])

    app = FastAPI(
        title="NEXO — Sistema Integrado de Resiliência Climática (Pelotas / RS)",
        version="1.0.0-hackathon",
        description=(
            "API REST do ecossistema NEXO: Motor de Inteligência Territorial (Monte Carlo, "
            "inundação conectada, vulnerabilidade social, grafo viário NetworkX e otimização logística), "
            "Base de Conhecimento Municipal SQLite, alertas com aprovação humana, canais gratuitos "
            "WhatsApp/SMS e sincronização Offline-First para o Mobile PWA."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.db = db
    app.state.orchestrator = orchestrator

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "timestamp": utc_now(),
            "municipality_id": "4314407",
            "engine_version": "0.2.0-experimental",
            "sgb_sectors": len(db.bundle["sgb_sectors"]["items"]),
            "atlas_events": len(db.bundle["events"]),
            "shelters": len(db.list_shelters()),
            "paid_apis_used": False,
        }

    @app.get("/api/bootstrap")
    def bootstrap() -> dict[str, Any]:
        """Retorna snapshot completo (dados reais + estado operacional do SQLite + simulação padrão)."""
        shelters = db.list_shelters()
        reports = db.list_reports()
        sim_default = orchestrator.run(
            hazard_mode="compound",
            water_level_rel_m=1.2,
            rain_24h_mm=85.0,
            wind_sse_kmh=45.0,
            horizon_hours=24,
            n_scenarios=60,
            shelters=shelters,
            blocked_reports=reports,
        )
        damages = db.list_damages()
        ai_plan = run_ai_logistics_plan(
            orchestrator=orchestrator,
            sim_result=sim_default,
            shelters=shelters,
            reports=reports,
            damages=damages,
        )
        return {
            "static": db.bundle,
            "operational": {
                "shelters": shelters,
                "alerts": db.list_alerts(),
                "outbox": db.list_outbox(),
                "reports": reports,
                "missions": db.list_missions(),
                "batches": db.list_batches(),
                "damages": damages,
            },
            "simulation": sim_default,
            "ai_logistics": ai_plan,
        }

    @app.post("/api/engine/simulate")
    def simulate(req: SimulationRequest) -> dict[str, Any]:
        return orchestrator.run(
            hazard_mode=req.hazard_mode,
            water_level_rel_m=req.water_level_rel_m,
            rain_24h_mm=req.rain_24h_mm,
            wind_sse_kmh=req.wind_sse_kmh,
            balance_90d_mm=req.balance_90d_mm,
            horizon_hours=req.horizon_hours,
            n_scenarios=req.n_scenarios,
            shelters=db.list_shelters(),
            blocked_reports=db.list_reports(),
        )

    # ---------------- ALERTAS & CANAIS WHATSAPP / SMS ----------------
    @app.get("/api/alerts")
    def list_alerts() -> dict[str, Any]:
        return {"alerts": db.list_alerts(), "outbox": db.list_outbox()}

    @app.post("/api/alerts")
    def create_alert(req: AlertCreate) -> dict[str, Any]:
        return db.create_alert(req.model_dump())

    @app.post("/api/alerts/{alert_id}/approve")
    def approve_alert(alert_id: int, req: AlertApprove) -> dict[str, Any]:
        res = db.approve_and_dispatch_alert(
            alert_id, approved_by=req.approved_by, dispatch_channels=req.dispatch_channels
        )
        if not res:
            raise HTTPException(status_code=404, detail="Alerta não encontrado")
        return res

    # ---------------- RELATOS DA POPULAÇÃO ----------------
    @app.get("/api/reports")
    def list_reports() -> list[dict[str, Any]]:
        return db.list_reports()

    @app.post("/api/reports")
    def create_report(req: ReportCreate) -> dict[str, Any]:
        return db.create_report(req.model_dump())

    @app.patch("/api/reports/{report_id}")
    def update_report(report_id: int, req: ReportUpdate) -> dict[str, Any]:
        res = db.update_report(
            report_id,
            status=req.status,
            create_mission=req.create_mission,
            assigned_to=req.assigned_to,
        )
        if not res:
            raise HTTPException(status_code=404, detail="Relato não encontrado")
        return res

    # ---------------- MISSÕES OPERACIONAIS ----------------
    @app.get("/api/missions")
    def list_missions() -> list[dict[str, Any]]:
        return db.list_missions()

    @app.post("/api/missions")
    def create_mission(req: MissionCreate) -> dict[str, Any]:
        return db.create_mission(req.model_dump())

    @app.patch("/api/missions/{mission_id}")
    def update_mission(mission_id: int, req: MissionUpdate) -> dict[str, Any]:
        res = db.update_mission(mission_id, req.model_dump())
        if not res:
            raise HTTPException(status_code=404, detail="Missão não encontrada")
        return res

    # ---------------- ABRIGOS ----------------
    @app.get("/api/shelters")
    def list_shelters() -> list[dict[str, Any]]:
        return db.list_shelters()

    @app.patch("/api/shelters/{shelter_id}")
    def update_shelter(shelter_id: int, req: ShelterUpdate) -> dict[str, Any]:
        res = db.update_shelter(shelter_id, req.model_dump())
        if not res:
            raise HTTPException(status_code=404, detail="Abrigo não encontrado")
        return res

    # ---------------- LOGÍSTICA & RASTREABILIDADE ----------------
    @app.post("/api/logistics/optimize")
    def optimize_logistics(req: LogisticsOptimizeRequest) -> dict[str, Any]:
        sim = orchestrator.run(
            hazard_mode=req.hazard_mode,
            water_level_rel_m=req.water_level_rel_m,
            rain_24h_mm=req.rain_24h_mm,
            wind_sse_kmh=req.wind_sse_kmh,
            horizon_hours=req.horizon_hours,
            n_scenarios=40,
            shelters=db.list_shelters(),
            blocked_reports=db.list_reports(),
        )
        return {
            "horizon_hours": req.horizon_hours,
            "isolated_communities": sim["mobility_graph"]["isolated_communities"],
            **sim["logistics_preview"],
        }

    @app.post("/api/logistics/ai-plan")
    def ai_logistics_plan(req: AILogisticsPlanRequest) -> dict[str, Any]:
        shelters = db.list_shelters()
        reports = db.list_reports()
        damages = db.list_damages()
        sim = orchestrator.run(
            hazard_mode=req.hazard_mode,
            water_level_rel_m=req.water_level_rel_m,
            rain_24h_mm=req.rain_24h_mm,
            wind_sse_kmh=req.wind_sse_kmh,
            horizon_hours=req.horizon_hours,
            n_scenarios=40,
            shelters=shelters,
            blocked_reports=reports,
        )
        return run_ai_logistics_plan(
            orchestrator=orchestrator,
            sim_result=sim,
            shelters=shelters,
            reports=reports,
            damages=damages,
            fleet_cfg=req.fleet.model_dump(),
        )

    @app.post("/api/logistics/ai-approve")
    def ai_logistics_approve(req: AILogisticsApproveRequest) -> dict[str, Any]:
        """Aprova plano da IA em 1 clique: cria lotes rastreáveis SHA-256 + missões por veículo/equipe."""
        created_batches: list[dict[str, Any]] = []
        created_missions: list[dict[str, Any]] = []

        for vp in req.vehicle_plans:
            v_name = str(vp.get("vehicle_name", "Equipe Pelotas"))
            stops = vp.get("stops", [])
            if not stops:
                continue
            stop_summary = " → ".join(f"{st['stop_order']}. {st['destination_name']}" for st in stops)
            first_stop = stops[0]
            mis = db.create_mission(
                {
                    "title": f"Roteiro IA — {v_name} ({len(stops)} parada(s))",
                    "type": "resgate" if vp.get("vehicle_kind") == "boat" else "apoio_social",
                    "sector_id": first_stop.get("destination_id") if first_stop.get("destination_type") == "setor" else None,
                    "lat": float(first_stop.get("lat", -31.765)),
                    "lon": float(first_stop.get("lon", -52.33)),
                    "assigned_to": v_name,
                    "priority": "critica" if vp.get("vehicle_kind") == "boat" else "alta",
                }
            )
            db.update_mission(
                mis["id"],
                {
                    "status": "pendente",
                    "assigned_to": v_name,
                    "note": f"Roteiro IA ({vp.get('modal')}, {vp.get('total_weight_kg')} kg, ~{vp.get('eta_minutes')} min): {stop_summary}",
                },
            )
            created_missions.append(mis)

            for st in stops:
                for it in st.get("items", []):
                    b = db.create_batch(
                        {
                            "item_type": f"[Parada {st['stop_order']}] {it['item_label']}",
                            "quantity": int(it["quantity"]),
                            "unit": str(it["unit"]),
                            "destination_type": str(st.get("destination_type", "abrigo")),
                            "destination_id": str(st.get("destination_id", "")),
                            "destination_name": str(st.get("destination_name", "Pelotas")),
                            "assigned_driver": v_name,
                            "actor": req.approved_by,
                        }
                    )
                    created_batches.append(b)

        return {
            "approved_by": req.approved_by,
            "approved_at": utc_now(),
            "created_batches_count": len(created_batches),
            "created_missions_count": len(created_missions),
            "batches": created_batches,
            "missions": created_missions,
        }

    @app.get("/api/logistics/batches")
    def list_batches() -> list[dict[str, Any]]:
        return db.list_batches()

    @app.post("/api/logistics/batches")
    def create_batch(req: BatchCreate) -> dict[str, Any]:
        return db.create_batch(req.model_dump())

    @app.patch("/api/logistics/batches/{batch_id}")
    def advance_batch(batch_id: int, req: BatchAdvance) -> dict[str, Any]:
        res = db.advance_batch(batch_id, req.model_dump())
        if not res:
            raise HTTPException(status_code=404, detail="Lote não encontrado")
        return res

    @app.get("/api/logistics/trace/{tracking_code}")
    def trace_batch(tracking_code: str) -> dict[str, Any]:
        res = db.get_batch_by_code(tracking_code)
        if not res:
            raise HTTPException(status_code=404, detail="Código de rastreio não encontrado")
        return res

    # ---------------- MAPEAMENTO DE DANOS & APRENDIZADO HISTÓRICO ----------------
    @app.get("/api/damages")
    def list_damages() -> list[dict[str, Any]]:
        return db.list_damages()

    @app.post("/api/damages")
    def create_damage(req: DamageCreate) -> dict[str, Any]:
        return db.create_damage(req.model_dump())

    @app.post("/api/history/learn")
    def learn_history() -> dict[str, Any]:
        return db.consolidate_historical_learning()

    # ---------------- SINCRONIZAÇÃO OFFLINE EM LOTE (PWA) ----------------
    @app.post("/api/sync/offline")
    def sync_offline(req: OfflineSyncPayload) -> dict[str, Any]:
        synced: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []

        for item in req.items:
            try:
                p = dict(item.payload)
                if item.kind == "report":
                    p["client_local_id"] = item.client_local_id
                    p.setdefault("offline_created_at", item.created_at)
                    rec = db.create_report(p)
                    synced.append({"client_local_id": item.client_local_id, "kind": item.kind, "id": rec["id"]})
                elif item.kind == "mission_update":
                    mid = int(p.pop("mission_id"))
                    rec = db.update_mission(mid, p)
                    if not rec:
                        raise ValueError(f"Missão {mid} não encontrada")
                    synced.append({"client_local_id": item.client_local_id, "kind": item.kind, "id": mid})
                elif item.kind == "batch_advance":
                    bid = int(p.pop("batch_id"))
                    rec = db.advance_batch(bid, p)
                    if not rec:
                        raise ValueError(f"Lote {bid} não encontrado")
                    synced.append({"client_local_id": item.client_local_id, "kind": item.kind, "id": bid})
                elif item.kind == "damage":
                    p["client_local_id"] = item.client_local_id
                    rec = db.create_damage(p)
                    synced.append({"client_local_id": item.client_local_id, "kind": item.kind, "id": rec["id"]})
            except Exception as exc:
                errors.append({"client_local_id": item.client_local_id, "error": str(exc)})

        return {
            "synced_at": utc_now(),
            "synced_count": len(synced),
            "error_count": len(errors),
            "synced": synced,
            "errors": errors,
        }

    # ---------------- SERVIÇO ESTÁTICO WEB & MOBILE PWA ----------------
    @app.get("/mobile")
    def mobile_redirect() -> RedirectResponse:
        return RedirectResponse(url="/mobile/")

    @app.get("/mobile/sw.js")
    def mobile_sw() -> FileResponse:
        sw_file = DASH_DIR / "mobile" / "sw.js"
        return FileResponse(
            sw_file,
            media_type="application/javascript",
            headers={"Service-Worker-Allowed": "/mobile/", "Cache-Control": "no-store"},
        )

    @app.get("/mobile/manifest.webmanifest")
    def mobile_manifest() -> FileResponse:
        return FileResponse(
            DASH_DIR / "mobile" / "manifest.webmanifest",
            media_type="application/manifest+json",
            headers={"Cache-Control": "no-store"},
        )

    if DASH_DIR.exists():
        app.mount("/", StaticFiles(directory=str(DASH_DIR), html=True), name="static")

    return app


app = create_app()
