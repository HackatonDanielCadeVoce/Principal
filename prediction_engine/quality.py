"""Controle de qualidade e integridade de entradas (Seção 4.2 de NEXO_motor_preditivo.md)."""

from __future__ import annotations

from typing import Any


def assess_input_quality(features: dict[str, Any], required: list[str]) -> dict[str, Any]:
    """Avalia completude e plausibilidade física sem imputar zeros a dados ausentes."""
    present = [k for k in required if features.get(k) is not None]
    missing = [k for k in required if features.get(k) is None]
    completeness = len(present) / len(required) if required else 1.0

    flags: list[str] = []
    warnings: list[str] = []

    if missing:
        flags.append("missing_required_inputs")
        warnings.append(f"Campos ausentes (não imputados como zero): {', '.join(missing)}")

    # Verificações de plausibilidade física
    rain = features.get("rain_24h_mm")
    if rain is not None and (rain < 0 or rain > 500):
        flags.append("implausible_rain_24h")
        warnings.append(f"Chuva 24h fora da faixa física esperada (0..500 mm): {rain}")

    level = features.get("water_level_rel_m")
    if level is not None and (level < -1.0 or level > 6.0):
        flags.append("implausible_water_level")
        warnings.append(f"Nível relativo fora da faixa plausível (-1..6 m): {level}")

    wind = features.get("wind_sse_kmh")
    if wind is not None and (wind < 0 or wind > 180):
        flags.append("implausible_wind_speed")
        warnings.append(f"Vento fora da faixa física (0..180 km/h): {wind}")

    # Flags estruturais auditadas em Pelotas (NEXO_chuva_inundacao_seca_impactos.md)
    if not features.get("dem_anadem_loaded", False):
        flags.append("simulated_relief_fallback_no_anadem_dem")
    if not features.get("hidrosens_datum_verified", False):
        flags.append("sensor_datum_and_units_pending")
    if not features.get("sanep_drainage_loaded", False):
        flags.append("urban_microdrainage_cadastre_pending")

    return {
        "valid": len(missing) == 0,
        "completeness": round(completeness, 3),
        "missing": missing,
        "flags": flags,
        "warnings": warnings,
        "validation_status": "experimental",
    }
