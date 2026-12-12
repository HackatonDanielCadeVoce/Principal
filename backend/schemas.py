"""Esquemas Pydantic da API FastAPI do ecossistema NEXO."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class SimulationRequest(BaseModel):
    hazard_mode: Literal["compound", "lagoon", "rain"] = "compound"
    water_level_rel_m: float = Field(1.2, ge=0.0, le=3.5)
    rain_24h_mm: float = Field(85.0, ge=0.0, le=350.0)
    wind_sse_kmh: float = Field(45.0, ge=0.0, le=140.0)
    balance_90d_mm: float = Field(-40.0, ge=-600.0, le=800.0)
    horizon_hours: int = Field(24, ge=0, le=72)
    n_scenarios: int = Field(60, ge=15, le=200)


class AlertCreate(BaseModel):
    phase: Literal["antes", "durante"] = "antes"
    severity: Literal["atencao", "alerta", "emergencia"] = "alerta"
    hazard_type: str = "compound"
    target_sectors: list[str] = Field(default_factory=list)
    title: str = Field(..., min_length=3, max_length=180)
    message_pop: str = Field(..., min_length=5, max_length=1200)
    message_ops: str = Field("", max_length=1200)
    created_by: str = "Motor NEXO (Sugestão)"


class AlertApprove(BaseModel):
    approved_by: str = Field("Coordenador Defesa Civil", min_length=2, max_length=120)
    dispatch_channels: bool = True


class ReportCreate(BaseModel):
    source_profile: Literal["populacao", "voluntario", "entregador", "gestor"] = "populacao"
    reporter_name: str = Field("Morador(a) Pelotas", max_length=100)
    category: Literal["alagamento", "via_bloqueada", "pessoa_ilhada", "falta_agua", "dano_imovel"] = "alagamento"
    lat: float = Field(-31.765, ge=-32.5, le=-31.0)
    lon: float = Field(-52.33, ge=-53.2, le=-51.8)
    sector_id: str | None = None
    description: str = Field(..., min_length=3, max_length=1000)
    severity: Literal["baixa", "media", "alta", "critica"] = "alta"
    photo_data_url: str | None = None
    client_local_id: str | None = None
    offline_created_at: str | None = None


class ReportUpdate(BaseModel):
    status: Literal["novo", "verificado", "duplicado", "resolvido"]
    create_mission: bool = False
    assigned_to: str = "Equipe Campo Defesa Civil"


class MissionCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=180)
    type: Literal["resgate", "vistoria", "abrigo", "desobstrucao", "apoio_social"] = "vistoria"
    sector_id: str | None = None
    lat: float = -31.765
    lon: float = -52.33
    assigned_to: str = "Voluntários / Defesa Civil"
    priority: Literal["baixa", "media", "alta", "critica"] = "alta"
    linked_report_id: int | None = None


class MissionUpdate(BaseModel):
    status: Literal["pendente", "em_andamento", "concluida"]
    assigned_to: str | None = None
    note: str | None = None


class ShelterUpdate(BaseModel):
    current_occupancy: int = Field(..., ge=0, le=2000)
    capacity: int | None = Field(None, ge=10, le=3000)
    status: Literal["ativo", "em_preparacao", "lotado", "fechado"] | None = None
    needs_note: str | None = None


class LogisticsOptimizeRequest(BaseModel):
    hazard_mode: Literal["compound", "lagoon", "rain"] = "compound"
    water_level_rel_m: float = 1.2
    rain_24h_mm: float = 85.0
    wind_sse_kmh: float = 45.0
    horizon_hours: int = 24


class FleetConfig(BaseModel):
    trucks: int = Field(2, ge=0, le=6)
    pickups_4x4: int = Field(2, ge=0, le=6)
    boats: int = Field(1, ge=0, le=5)
    field_teams: int = Field(2, ge=0, le=6)


class AILogisticsPlanRequest(BaseModel):
    hazard_mode: Literal["compound", "lagoon", "rain"] = "compound"
    water_level_rel_m: float = 1.2
    rain_24h_mm: float = 85.0
    wind_sse_kmh: float = 45.0
    horizon_hours: int = 24
    fleet: FleetConfig = Field(default_factory=FleetConfig)


class AILogisticsApproveRequest(BaseModel):
    approved_by: str = "Coordenador Defesa Civil"
    vehicle_plans: list[dict[str, Any]] = Field(default_factory=list)


class BatchCreate(BaseModel):
    item_type: str = Field(..., min_length=2, max_length=120)
    quantity: int = Field(..., ge=1, le=500000)
    unit: str = "unidades"
    origin: str = "Hub Central Defesa Civil Pelotas"
    destination_type: Literal["abrigo", "setor"] = "abrigo"
    destination_id: str = ""
    destination_name: str = Field(..., min_length=2, max_length=180)
    assigned_driver: str = "Entregador Voluntário"
    actor: str = "Gestor Logístico"


class BatchAdvance(BaseModel):
    status: Literal["planejado", "despachado", "em_transito", "entregue"]
    actor: str = "Entregador"
    lat: float | None = None
    lon: float | None = None
    note: str = ""


class DamageCreate(BaseModel):
    sector_id: str | None = None
    lat: float = -31.765
    lon: float = -52.33
    category: Literal["habitacao", "escola", "saude", "ponte_via", "agricultura"] = "habitacao"
    severity: Literal["parcial", "severo", "destruido"] = "parcial"
    affected_units: int = Field(1, ge=1, le=50000)
    estimated_loss_brl: float = Field(0.0, ge=0.0)
    description: str = Field(..., min_length=3, max_length=1000)
    reporter: str = "Vistoria de Campo"
    client_local_id: str | None = None


class OfflineQueueItem(BaseModel):
    client_local_id: str
    kind: Literal["report", "mission_update", "batch_advance", "damage"]
    payload: dict[str, Any]
    created_at: str | None = None


class OfflineSyncPayload(BaseModel):
    items: list[OfflineQueueItem] = Field(default_factory=list)
