"""
Motor de cenários e incerteza (Seção 11 de NEXO_motor_preditivo.md).

Embasamento empírico híbrido:
- Chuva, vento e correlação conjunta chuva×vento: amostrados por bootstrap empírico
  dos resíduos/multiplicadores observados nos 1.602 dias chuvosos (>=10 mm) da série
  histórica ERA5 de Pelotas (1990–2025, 13.149 dias), escalados pela curva empírica
  de crescimento da incerteza de persistência em 24h / 48h / 72h.
- Nível lagunar e erro altimétrico: componentes paramétricos (acoplados ao choque
  vento+chuva), explicitamente sinalizados como pendentes de calibração até confirmação
  de datum das réguas HidroSens e séries multievento de manchas observadas.

Mantém `calibrated_probability = None` e `validation_status = "experimental"`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
ERA5_PELOTAS_CSV = ROOT / "data" / "processed" / "pelotas" / "ambiental" / "era5_pelotas_diario.csv"


@lru_cache(maxsize=1)
def load_era5_empirical_basis() -> dict[str, Any]:
    """
    Extrai estatísticas e pares empíricos (chuva, vento) dos 36 anos reais
    do ERA5 em Pelotas (1990–2025) para alimentar o bootstrap do Monte Carlo.
    """
    if not ERA5_PELOTAS_CSV.exists():
        return {
            "available": False,
            "method": "parametric_fallback_no_era5",
            "source_file": str(ERA5_PELOTAS_CSV),
            "source_days": 0,
            "wet_days_n": 0,
        }

    df = pd.read_csv(ERA5_PELOTAS_CSV)
    rain_all = df["precipitation_sum"].to_numpy(dtype=float)
    wind_all = df["wind_speed_10m_max"].to_numpy(dtype=float)
    wdir_all = df["wind_direction_10m_dominant"].to_numpy(dtype=float)

    # Componente de vento S/SE (~165°) que represa a Lagoa dos Patos contra Pelotas
    sse_cos = np.clip(np.cos(np.deg2rad(wdir_all - 165.0)), 0.0, 1.0)
    wind_sse_all = wind_all * sse_cos

    rain_3d = pd.Series(rain_all).rolling(3).sum().dropna().to_numpy(dtype=float)

    wet_mask = rain_all >= 10.0
    ext_mask = rain_all >= 25.0
    wet_rain = rain_all[wet_mask]
    wet_wind = wind_all[wet_mask]
    wet_wind_sse = wind_sse_all[wet_mask]

    # Anomalias relativas empíricas centradas em 0: (x / mean - 1), preservando assimetria
    # e correlação conjunta real entre precipitação e vento em dias chuvosos de Pelotas.
    rain_rel_anom = (wet_rain / float(np.mean(wet_rain))) - 1.0
    wind_rel_anom = (wet_wind / float(np.mean(wet_wind))) - 1.0
    # Trunca extremos muito acima de 2.5x para manter estabilidade sob multiplicação por cenário
    rain_rel_anom = np.clip(rain_rel_anom, -0.75, 2.0)
    wind_rel_anom = np.clip(wind_rel_anom, -0.65, 1.4)

    # Curva empírica de crescimento de erro de persistência em 24h, 48h, 72h
    mean_w = float(np.mean(wind_all))
    pers_24h = float(np.std(wind_all[1:] - wind_all[:-1]) / mean_w)
    pers_48h = float(np.std(wind_all[2:] - wind_all[:-2]) / mean_w)
    pers_72h = float(np.std(wind_all[3:] - wind_all[:-3]) / mean_w)

    corr_all = float(np.corrcoef(rain_all, wind_all)[0, 1])
    corr_wet = float(np.corrcoef(wet_rain, wet_wind)[0, 1])
    corr_wet_sse = float(np.corrcoef(wet_rain, wet_wind_sse)[0, 1])

    return {
        "available": True,
        "method": "empirical_era5_bootstrap_plus_parametric_level",
        "source_name": "ERA5 Reanálise Diária — Pelotas (-31,77; -52,34)",
        "period": f"{df['date'].iloc[0]} a {df['date'].iloc[-1]}",
        "source_days": int(len(df)),
        "wet_days_n": int(wet_mask.sum()),
        "extreme_days_25mm_n": int(ext_mask.sum()),
        "empirical_rain_cv_wet": round(float(np.std(wet_rain) / np.mean(wet_rain)), 3),
        "empirical_wind_cv_wet": round(float(np.std(wet_wind) / np.mean(wet_wind)), 3),
        "empirical_corr_rain_wind_all": round(corr_all, 3),
        "empirical_corr_rain_wind_wet": round(corr_wet, 3),
        "empirical_corr_rain_sse_wet": round(corr_wet_sse, 3),
        "p90_daily_rain_mm": round(float(np.percentile(rain_all, 90)), 1),
        "p99_daily_rain_mm": round(float(np.percentile(rain_all, 99)), 1),
        "p99_3d_rain_mm": round(float(np.percentile(rain_3d, 99)), 1),
        "persistence_rel_std": {
            "24h": round(pers_24h, 3),
            "48h": round(pers_48h, 3),
            "72h": round(pers_72h, 3),
        },
        "empirically_grounded": [
            "dispersao_e_assimetria_chuva_24h (ERA5 1990-2025)",
            "dispersao_vento_e_correlacao_chuva_vento (1.602 dias chuvosos >=10mm)",
            "curva_crescimento_incerteza_24h_48h_72h (persistência ERA5)",
        ],
        "parametric_uncalibrated": [
            "nivel_lagunar_e_datum_hidrosens (sem série longa harmonizada)",
            "erro_altimetrico_dem_e_diques (sem ANADEM/SANEP calibrados)",
        ],
        "_rain_anom": rain_rel_anom,
        "_wind_anom": wind_rel_anom,
    }


def _horizon_uncertainty_scale(horizon_hours: int, basis: dict[str, Any]) -> float:
    """
    Escala a dispersão conforme o horizonte temporal usando a razão empírica
    observada na persistência de 24h / 48h / 72h do ERA5 em Pelotas.
    """
    if basis.get("available"):
        p = basis["persistence_rel_std"]
        # Curva interpolada: 0h -> 0.14, 24h -> p24*0.75, 48h -> p48*0.80, 72h -> p72*0.85
        xs = np.array([0.0, 6.0, 12.0, 24.0, 48.0, 72.0])
        ys = np.array([0.12, p["24h"] * 0.45, p["24h"] * 0.62, p["24h"] * 0.78, p["48h"] * 0.82, p["72h"] * 0.88])
        return float(np.interp(float(horizon_hours), xs, ys))
    return 0.08 + 0.16 * min(1.0, horizon_hours / 72.0)


def _evaluate_sector_score(
    sector: dict[str, Any],
    hazard_mode: str,
    level_m: float,
    rain_mm: float,
    wind_kmh: float,
    horizon_hours: int,
    relief_noise: float,
) -> tuple[float, float]:
    rain_curve = (
        0.15
        if horizon_hours == 0
        else min(1.0, 0.25 + 0.75 * float(np.sin(min(horizon_hours / 36.0, 1.0) * (np.pi / 2.0))))
    )
    lagoon_curve = 0.10 if horizon_hours == 0 else min(1.0, (horizon_hours / 60.0) ** 0.75)

    level_norm = min(1.3, max(0.0, level_m) / 2.3)
    rain_norm = min(1.3, max(0.0, rain_mm) / 155.0)
    wind_factor = 1.0 + (max(0.0, wind_kmh) / 100.0) * 0.30

    lagoon_p = level_norm * wind_factor * lagoon_curve
    rain_p = rain_norm * rain_curve

    if hazard_mode == "lagoon":
        rain_p *= 0.15
    elif hazard_mode == "rain":
        lagoon_p *= 0.20
    else:
        rain_p *= 1.0 + 0.25 * lagoon_p

    mech = sector.get("dominant_mechanism", "pluvial_e_canal")
    if mech == "lagunar_e_vento":
        score = 0.78 * lagoon_p + 0.22 * rain_p
    elif mech == "lagunar_e_canal":
        score = 0.58 * lagoon_p + 0.38 * rain_p
    elif mech == "pluvial_urbano":
        score = 0.15 * lagoon_p + 0.80 * rain_p
    else:
        score = 0.42 * lagoon_p + 0.55 * rain_p

    threshold = max(0.22, float(sector.get("sim_flood_threshold", 0.50)) + relief_noise)
    ratio = score / threshold
    index = max(0.0, min(1.0, 0.50 * ratio))

    typ_m = float(sector.get("typical_depth_cm", 40)) / 100.0
    max_m = float(sector.get("max_depth_cm", 90)) / 100.0
    if index < 0.36:
        depth_m = 0.0
    else:
        t = (index - 0.36) / 0.64
        depth_m = typ_m * 0.45 + t * max(0.1, max_m - typ_m * 0.45)

    return index, depth_m


def run_monte_carlo_scenarios(
    sectors: list[dict[str, Any]],
    *,
    hazard_mode: str = "compound",
    water_level_rel_m: float = 1.2,
    rain_24h_mm: float = 85.0,
    wind_sse_kmh: float = 45.0,
    horizon_hours: int = 24,
    n_scenarios: int = 60,
    seed: int = 42,
) -> dict[str, Any]:
    """
    Executa ensemble Monte Carlo com bootstrap empírico de (chuva, vento) sobre
    os 36 anos reais do ERA5 de Pelotas + incerteza paramétrica de nível/DEM.
    """
    basis = load_era5_empirical_basis()
    rng = np.random.default_rng(seed + int(horizon_hours))
    h_scale = _horizon_uncertainty_scale(horizon_hours, basis)

    if basis.get("available"):
        # Bootstrap empírico pareado dos 1.602 dias chuvosos reais de Pelotas (1990–2025)
        n_wet = len(basis["_rain_anom"])
        idx = rng.integers(0, n_wet, size=n_scenarios)
        rain_anom = basis["_rain_anom"][idx]
        wind_anom = basis["_wind_anom"][idx]

        # Normaliza pelo CV empírico para que h_scale controle suavemente a amplitude por horizonte
        # mantendo intactas a assimetria direita da chuva e a correlação real chuva×vento!
        rain_z = rain_anom / max(0.1, basis["empirical_rain_cv_wet"])
        wind_z = wind_anom / max(0.1, basis["empirical_wind_cv_wet"])

        rain_samples = np.clip(rain_24h_mm * (1.0 + h_scale * 1.15 * rain_z), 0.0, 350.0)
        wind_samples = np.clip(wind_sse_kmh * (1.0 + h_scale * 0.85 * wind_z), 0.0, 140.0)
        # Nível lagunar: acoplado ao choque empírico (vento + chuva) + ruído hidrológico paramétrico
        hydro_shock = 0.45 * wind_z + 0.30 * rain_z + 0.55 * rng.normal(0.0, 1.0, size=n_scenarios)
        level_samples = np.clip(water_level_rel_m * (1.0 + h_scale * 0.68 * hydro_shock), 0.0, 3.5)
    else:
        common_shock = rng.normal(0.0, 1.0, size=n_scenarios)
        level_samples = np.clip(
            water_level_rel_m * (1.0 + h_scale * (0.65 * common_shock + 0.35 * rng.normal(0, 1, n_scenarios))),
            0.0,
            3.5,
        )
        rain_samples = np.clip(
            rain_24h_mm * (1.0 + h_scale * 1.25 * (0.60 * common_shock + 0.40 * rng.normal(0, 1, n_scenarios))),
            0.0,
            320.0,
        )
        wind_samples = np.clip(
            wind_sse_kmh * (1.0 + h_scale * 0.9 * (0.50 * common_shock + 0.50 * rng.normal(0, 1, n_scenarios))),
            0.0,
            130.0,
        )

    sector_stats: dict[str, dict[str, Any]] = {}
    total_exposed_per_run = np.zeros(n_scenarios, dtype=float)

    for s in sectors:
        sid = s["id"]
        pop = float(s.get("people_estimated", 0))
        indices = np.zeros(n_scenarios, dtype=float)
        depths = np.zeros(n_scenarios, dtype=float)
        exposed = np.zeros(n_scenarios, dtype=float)

        relief_noises = rng.normal(0.0, 0.055, size=n_scenarios)

        for k in range(n_scenarios):
            idx_val, d_m = _evaluate_sector_score(
                s,
                hazard_mode,
                float(level_samples[k]),
                float(rain_samples[k]),
                float(wind_samples[k]),
                horizon_hours,
                float(relief_noises[k]),
            )
            indices[k] = idx_val
            depths[k] = d_m
            if idx_val < 0.30:
                frac = 0.0
            else:
                frac = min(0.90, ((idx_val - 0.30) / 0.70) * 0.90)
            exposed[k] = pop * frac

        total_exposed_per_run += exposed
        inundated_freq = float(np.mean(indices >= 0.36))
        severe_freq = float(np.mean(indices >= 0.56))
        med_idx = float(np.median(indices))

        if med_idx >= 0.78:
            status, status_label = "critico", "Crítico"
        elif med_idx >= 0.56:
            status, status_label = "alerta", "Alerta"
        elif med_idx >= 0.36:
            status, status_label = "atencao", "Atenção"
        else:
            status, status_label = "normal", "Normal"

        sector_stats[sid] = {
            "sector_id": sid,
            "scenario_inundation_frequency": round(inundated_freq, 3),
            "severe_scenario_frequency": round(severe_freq, 3),
            "calibrated_probability": None,
            "median_index": round(med_idx, 3),
            "status": status,
            "status_label": status_label,
            "depth_m_p10": round(float(np.percentile(depths, 10)), 2),
            "depth_m_p50": round(float(np.percentile(depths, 50)), 2),
            "depth_m_p90": round(float(np.percentile(depths, 90)), 2),
            "exposed_p10": int(round(float(np.percentile(exposed, 10)))),
            "exposed_p50": int(round(float(np.percentile(exposed, 50)))),
            "exposed_p90": int(round(float(np.percentile(exposed, 90)))),
            "expected_exposure_people": int(round(float(np.mean(exposed)))),
        }

    # Metadados públicos (sem arrays internos)
    public_basis = {k: v for k, v in basis.items() if not k.startswith("_")}

    return {
        "n_scenarios": n_scenarios,
        "horizon_hours": horizon_hours,
        "horizon_spread_pct": round(h_scale * 100, 1),
        "empirical_basis": public_basis,
        "total_exposed_p10": int(round(float(np.percentile(total_exposed_per_run, 10)))),
        "total_exposed_p50": int(round(float(np.percentile(total_exposed_per_run, 50)))),
        "total_exposed_p90": int(round(float(np.percentile(total_exposed_per_run, 90)))),
        "total_expected_exposure": int(round(float(np.mean(total_exposed_per_run)))),
        "sectors": sector_stats,
    }
