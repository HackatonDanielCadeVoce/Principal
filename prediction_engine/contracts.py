"""Contratos de modelo e saída canônica (Seção 12 de NEXO_motor_preditivo.md)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Protocol


class HazardModel(Protocol):
    model_id: str
    version: str
    hazard_type: str

    def required_features(self) -> list[str]: ...

    def validate_inputs(self, features: dict[str, Any]) -> dict[str, Any]: ...

    def predict(self, features: dict[str, Any], horizon_hours: int) -> dict[str, Any]: ...


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_output_contract(
    *,
    territory_id: str,
    hazard_type: str,
    model_id: str,
    model_version: str,
    horizon_hours: int,
    scenario_inundation_frequency: float,
    estimated_depth_m: float | None,
    exposure_population: int,
    exposure_dwellings: int,
    critical_facilities: int,
    social_index: float,
    priority: str,
    data_completeness: float,
    quality_flags: list[str],
    status: str = "simulated",
    municipality_id: str = "4314407",
) -> dict[str, Any]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    valid = now + timedelta(hours=horizon_hours)
    return {
        "municipality_id": municipality_id,
        "territory_id": territory_id,
        "hazard_type": hazard_type,
        "model_id": model_id,
        "model_version": model_version,
        "issued_at": now.isoformat().replace("+00:00", "Z"),
        "valid_at": valid.isoformat().replace("+00:00", "Z"),
        "forecast_horizon_hours": horizon_hours,
        "hazard": {
            "scenario_inundation_frequency": round(float(scenario_inundation_frequency), 3),
            "calibrated_probability": None,
            "estimated_depth_m": None if estimated_depth_m is None else round(float(estimated_depth_m), 2),
        },
        "exposure": {
            "population": int(exposure_population),
            "buildings": int(exposure_dwellings),
            "critical_facilities": int(critical_facilities),
        },
        "vulnerability": {
            "social_index": round(float(social_index), 3),
        },
        "impact": {
            "priority": priority,
        },
        "quality": {
            "data_completeness": round(float(data_completeness), 3),
            "validation_status": "experimental",
            "flags": quality_flags,
        },
        "status": status,
    }
