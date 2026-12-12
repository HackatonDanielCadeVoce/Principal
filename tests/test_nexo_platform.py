"""Suíte automatizada de testes unitários e de integração do ecossistema NEXO."""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

import numpy as np
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.api import create_app
from prediction_engine.models.flood import build_parametric_pelotas_dem, simulate_flood


class TestPredictionEngine(unittest.TestCase):
    def test_connected_flood_blocks_disconnected_lowland(self) -> None:
        dem, water_mask = build_parametric_pelotas_dem()
        # Cota moderada (1.0m): depressão isolada em [5:8, 5:8] tem cota 0.35m,
        # mas está cercada por terreno > 1.0m, portanto NÃO pode ser inundada!
        flooded, depth = simulate_flood(dem, water_mask, water_level=1.0)
        self.assertTrue(flooded[-3, -3], "Célula baixa conectada ao corpo hídrico deve inundar")
        self.assertFalse(flooded[6, 6], "Depressão desconectada não pode inundar em binary_propagation")
        self.assertEqual(float(depth[6, 6]), 0.0)

    def test_connected_flood_preserves_nan(self) -> None:
        dem = np.array([[0.0, 0.5, np.nan], [0.0, 0.4, 0.3]])
        mask = np.array([[True, False, False], [True, False, False]])
        flooded, depth = simulate_flood(dem, mask, water_level=1.0)
        self.assertTrue(np.isnan(depth[0, 2]))
        self.assertTrue(flooded[1, 2])


class TestNexoFastAPIAndWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = pathlib.Path(self._tmp.name) / "nexo_test.db"
        self.app = create_app(db_path=self.db_path)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_health_docs_and_static_routes(self) -> None:
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        body = r_health.json()
        self.assertEqual(body["sgb_sectors"], 11)
        self.assertEqual(body["atlas_events"], 18)
        self.assertEqual(body["shelters"], 8)
        self.assertFalse(body["paid_apis_used"])

        self.assertEqual(self.client.get("/docs").status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/mobile/").status_code, 200)
        self.assertEqual(self.client.get("/mobile/sw.js").status_code, 200)
        self.assertEqual(self.client.get("/mobile/manifest.webmanifest").status_code, 200)

    def test_simulation_monte_carlo_and_graph_isolation(self) -> None:
        resp = self.client.post(
            "/api/engine/simulate",
            json={
                "hazard_mode": "compound",
                "water_level_rel_m": 1.3,
                "rain_24h_mm": 90,
                "wind_sse_kmh": 50,
                "horizon_hours": 24,
                "n_scenarios": 50,
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        u = data["uncertainty"]
        self.assertLessEqual(u["total_exposed_p10"], u["total_exposed_p50"])
        self.assertLessEqual(u["total_exposed_p50"], u["total_exposed_p90"])
        # Verifica embasamento empírico nos 36 anos reais do ERA5 Pelotas
        eb = u["empirical_basis"]
        self.assertTrue(eb["available"])
        self.assertEqual(eb["method"], "empirical_era5_bootstrap_plus_parametric_level")
        self.assertEqual(eb["source_days"], 13149)
        self.assertEqual(eb["wet_days_n"], 1602)
        self.assertEqual(len(data["sectors"]), 11)
        for sec in data["sectors"]:
            self.assertIsNone(sec["hazard"]["calibrated_probability"])
            f = sec["hazard"]["scenario_inundation_frequency"]
            self.assertGreaterEqual(f, 0.0)
            self.assertLessEqual(f, 1.0)
            self.assertEqual(sec["quality"]["validation_status"], "experimental")
        self.assertIn("RS_PELOTAS_SR_010_SGB", data["mobility_graph"]["isolated_ids"])
        # Verifica mancha real gerada por binary_propagation sobre o DEM em cache
        cf = data["models"]["connected_flood"]
        self.assertIn("plume", cf)
        self.assertGreater(cf["flooded_cells_count"], 20)
        self.assertGreater(cf["flooded_area_km2"], 2.0)

    def test_antes_durante_depois_and_offline_sync_end_to_end(self) -> None:
        # 1. ANTES: aprovar alerta inicial e gerar WhatsApp + SMS gratuitos
        alerts = self.client.get("/api/alerts").json()["alerts"]
        self.assertGreaterEqual(len(alerts), 1)
        aid = alerts[0]["id"]
        approved = self.client.post(
            f"/api/alerts/{aid}/approve",
            json={"approved_by": "Coordenador Teste", "dispatch_channels": True},
        )
        self.assertEqual(approved.status_code, 200)
        outbox = approved.json()["outbox_generated"]
        channels = {m["channel"] for m in outbox}
        self.assertEqual(channels, {"whatsapp", "sms"})
        self.assertTrue(any(m["deep_link"].startswith("https://wa.me/") for m in outbox))
        self.assertTrue(any(m["deep_link"].startswith("sms:") for m in outbox))

        # 2. DURANTE + OFFLINE SYNC: enviar relato de via_bloqueada + dano via fila offline
        sync_resp = self.client.post(
            "/api/sync/offline",
            json={
                "items": [
                    {
                        "client_local_id": "mob_rep_001",
                        "kind": "report",
                        "created_at": "2026-12-12T14:00:00Z",
                        "payload": {
                            "source_profile": "populacao",
                            "reporter_name": "Morador Laranjal",
                            "category": "via_bloqueada",
                            "sector_id": "RS_PELOTAS_SR_006_SGB",
                            "lat": -31.7649,
                            "lon": -52.2318,
                            "severity": "critica",
                            "description": "Av. Adolfo Fetter interrompida pela água",
                        },
                    },
                    {
                        "client_local_id": "mob_dmg_001",
                        "kind": "damage",
                        "payload": {
                            "sector_id": "RS_PELOTAS_SR_010_SGB",
                            "lat": -31.6993,
                            "lon": -52.1552,
                            "category": "habitacao",
                            "severity": "severo",
                            "affected_units": 12,
                            "estimated_loss_brl": 180000,
                            "description": "12 casas de madeira danificadas na orla Z3",
                            "reporter": "Voluntário Campo",
                        },
                    },
                ]
            },
        )
        self.assertEqual(sync_resp.status_code, 200)
        self.assertEqual(sync_resp.json()["synced_count"], 2)
        self.assertEqual(sync_resp.json()["error_count"], 0)

        # Idempotência do sync offline (não duplica se reenviado!)
        sync_again = self.client.post(
            "/api/sync/offline",
            json={
                "items": [
                    {
                        "client_local_id": "mob_rep_001",
                        "kind": "report",
                        "payload": {
                            "category": "via_bloqueada",
                            "lat": -31.7649,
                            "lon": -52.2318,
                            "description": "Duplicado de rede",
                        },
                    }
                ]
            },
        )
        self.assertEqual(sync_again.status_code, 200)
        self.assertEqual(len(self.client.get("/api/reports").json()), 1)

        # Converter relato em missão operacional
        rep_id = self.client.get("/api/reports").json()[0]["id"]
        upd = self.client.patch(
            f"/api/reports/{rep_id}",
            json={"status": "verificado", "create_mission": True, "assigned_to": "Equipe Laranjal"},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertIn("created_mission", upd.json())

        # 3. DEPOIS: otimização logística, criação de lote, entrega e rastreabilidade SHA-256
        opt = self.client.post("/api/logistics/optimize", json={"horizon_hours": 24}).json()
        self.assertGreater(opt["total_dispatch_orders"], 0)

        batch = self.client.post(
            "/api/logistics/batches",
            json={
                "item_type": "Cestas Básicas",
                "quantity": 60,
                "unit": "unidades",
                "destination_type": "abrigo",
                "destination_id": "2",
                "destination_name": "Laranjal — Escola Edmar Fetter",
                "assigned_driver": "Entregador 02",
            },
        ).json()
        code = batch["tracking_code"]
        bid = batch["id"]

        self.client.patch(f"/api/logistics/batches/{bid}", json={"status": "em_transito", "actor": "Entregador 02"})
        self.client.patch(f"/api/logistics/batches/{bid}", json={"status": "entregue", "actor": "Entregador 02"})

        traced = self.client.get(f"/api/logistics/trace/{code}").json()
        self.assertTrue(traced["chain_verified"])
        self.assertEqual(len(traced["trace"]), 3)
        self.assertEqual(traced["status"], "entregue")

        # 4. Aprendizado histórico preserva os 18 registros originais do Atlas
        learn = self.client.post("/api/history/learn").json()
        self.assertEqual(learn["atlas_official_events_preserved"], 18)
        self.assertEqual(learn["field_damage_records"], 1)
        self.assertTrue(learn["recalibration_ready"])

    def test_ai_logistics_nlp_dedup_milp_and_one_click_approve(self) -> None:
        # Envia 2 relatos quase duplicados no mesmo setor + 1 pedido de resgate na Colônia Z3
        self.client.post(
            "/api/reports",
            json={
                "source_profile": "populacao",
                "reporter_name": "Morador A",
                "category": "dano_imovel",
                "sector_id": "RS_PELOTAS_SR_003_SGB",
                "lat": -31.7509,
                "lon": -52.3644,
                "severity": "alta",
                "description": "Destelhou 5 casas na Cohab Guabiroba, precisamos de telhas e lonas urgente",
            },
        )
        self.client.post(
            "/api/reports",
            json={
                "source_profile": "populacao",
                "reporter_name": "Morador B",
                "category": "dano_imovel",
                "sector_id": "RS_PELOTAS_SR_003_SGB",
                "lat": -31.7510,
                "lon": -52.3645,
                "severity": "alta",
                "description": "Casas destelhadas na Cohab Guabiroba precisando de telhas e lonas",
            },
        )
        self.client.post(
            "/api/reports",
            json={
                "source_profile": "populacao",
                "reporter_name": "Pescador Z3",
                "category": "pessoa_ilhada",
                "sector_id": "RS_PELOTAS_SR_010_SGB",
                "lat": -31.6993,
                "lon": -52.1552,
                "severity": "critica",
                "description": "Idoso ilhado na Colônia Z3 precisando de barco e água potável",
            },
        )

        # Roda o motor IA MILP (cenário severo onde Z3 fica isolada)
        plan_resp = self.client.post(
            "/api/logistics/ai-plan",
            json={
                "hazard_mode": "compound",
                "water_level_rel_m": 1.6,
                "rain_24h_mm": 110,
                "wind_sse_kmh": 60,
                "horizon_hours": 36,
                "fleet": {"trucks": 2, "pickups_4x4": 2, "boats": 1, "field_teams": 1},
            },
        )
        self.assertEqual(plan_resp.status_code, 200)
        plan = plan_resp.json()
        self.assertEqual(plan["solver_status"], "optimal")
        self.assertGreaterEqual(plan["triage"]["duplicates_avoided"], 1)
        self.assertGreater(len(plan["prepositioning_windows"]), 0)
        self.assertGreater(len(plan["vehicle_plans"]), 0)

        # Garante que nenhuma parada isolada foi entregue por caminhão comum (restrição modal do MILP!)
        for vp in plan["vehicle_plans"]:
            self.assertLessEqual(vp["total_weight_kg"], vp["capacity_kg"] + 0.1)
            if vp["vehicle_kind"] in ("truck", "pickup_4x4"):
                for st in vp["stops"]:
                    self.assertNotEqual(st["access_status"], "isolated")

        # Aprovação em 1 clique cria lotes SHA-256 e missões no SQLite
        app_resp = self.client.post(
            "/api/logistics/ai-approve",
            json={"approved_by": "Coordenador Defesa Civil", "vehicle_plans": plan["vehicle_plans"]},
        )
        self.assertEqual(app_resp.status_code, 200)
        app_body = app_resp.json()
        self.assertGreater(app_body["created_batches_count"], 0)
        self.assertEqual(app_body["created_missions_count"], len(plan["vehicle_plans"]))


if __name__ == "__main__":
    unittest.main()
