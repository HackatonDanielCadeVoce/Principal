#!/usr/bin/env python3
"""
Consolida os dados reais auditados de Pelotas (RS) do projeto NEXO
em um bundle JSON estruturado para o dashboard interativo.

Nenhuma observação sintética substitui dados reais: campos de cenário
e simulação são marcados explicitamente com status 'simulado_experimental'.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw" / "pelotas"
DATA_PROC = ROOT / "data" / "processed" / "pelotas"
REPORTS = ROOT / "reports" / "pelotas"
OUT_FILE = ROOT / "dashboard" / "data" / "pelotas_dashboard.json"


# Metadados curados a partir do texto oficial do campo `descricao` de cada setor SGB 2025
# + parâmetros relativos de sensibilidade para o simulador condicional (explicitamente experimental)
SECTOR_CURATION: dict[str, dict[str, Any]] = {
    "RS_PELOTAS_SR_008_SGB": {
        "short_name": "Três Vendas (Rua Um)",
        "system": "Planície do Canal São Gonçalo e afluentes",
        "recurrence_label": "> 5 vezes/ano (todos os anos)",
        "recurrence_score": 5,
        "typical_depth_cm": 30,
        "max_depth_cm": 50,
        "typical_duration": "2 a 3 dias",
        "peak_months": "Maio a setembro",
        "dominant_mechanism": "pluvial_e_canal",
        "sim_flood_threshold": 0.28,
        "sim_rain_threshold_mm": 35,
    },
    "RS_PELOTAS_SR_007_SGB": {
        "short_name": "Sítio Floresta",
        "system": "Planície do Canal São Gonçalo e afluentes",
        "recurrence_label": "> 5 vezes/ano (todos os anos)",
        "recurrence_score": 5,
        "typical_depth_cm": 50,
        "max_depth_cm": 60,
        "typical_duration": "Recorrente no período chuvoso",
        "peak_months": "Maio a setembro",
        "dominant_mechanism": "pluvial_e_canal",
        "sim_flood_threshold": 0.30,
        "sim_rain_threshold_mm": 35,
    },
    "RS_PELOTAS_SR_010_SGB": {
        "short_name": "Colônia de Pescadores Z3",
        "system": "Margem da Lagoa dos Patos",
        "recurrence_label": "Quase todos os anos (ex.: 2015, 2023, mai/2024)",
        "recurrence_score": 5,
        "typical_depth_cm": 90,
        "max_depth_cm": 150,
        "typical_duration": "Dias a semanas (enchente lagunar)",
        "peak_months": "Maio a outubro",
        "dominant_mechanism": "lagunar_e_vento",
        "sim_flood_threshold": 0.22,
        "sim_rain_threshold_mm": 65,
    },
    "RS_PELOTAS_SR_009_SGB": {
        "short_name": "Vila Princesa",
        "system": "Planície do Canal São Gonçalo e afluentes",
        "recurrence_label": "Todos os anos (mai–set)",
        "recurrence_score": 4,
        "typical_depth_cm": 25,
        "max_depth_cm": 40,
        "typical_duration": "Até 1 hora (escoamento rápido)",
        "peak_months": "Maio a setembro",
        "dominant_mechanism": "pluvial_urbano",
        "sim_flood_threshold": 0.55,
        "sim_rain_threshold_mm": 40,
    },
    "RS_PELOTAS_SR_003_SGB": {
        "short_name": "Cohab Guabiroba",
        "system": "Planície do Canal São Gonçalo e afluentes",
        "recurrence_label": "Anual recente (2022, 2023, 2024)",
        "recurrence_score": 4,
        "typical_depth_cm": 50,
        "max_depth_cm": 220,
        "typical_duration": "Até 2 dias (em 2023 cobriu telhados)",
        "peak_months": "Maio a setembro",
        "dominant_mechanism": "pluvial_e_canal",
        "sim_flood_threshold": 0.35,
        "sim_rain_threshold_mm": 45,
    },
    "RS_PELOTAS_SR_006_SGB": {
        "short_name": "Laranjal e Balneário Valverde",
        "system": "Confluência Canal São Gonçalo / Lagoa dos Patos",
        "recurrence_label": "Grandes cheias (2012, 2015, mai/2024)",
        "recurrence_score": 3,
        "typical_depth_cm": 70,
        "max_depth_cm": 120,
        "typical_duration": "Até 21 dias (cheia de 2012)",
        "peak_months": "Maio a outubro",
        "dominant_mechanism": "lagunar_e_vento",
        "sim_flood_threshold": 0.38,
        "sim_rain_threshold_mm": 75,
    },
    "RS_PELOTAS_SR_005_SGB": {
        "short_name": "Balsa, Vila da Palha, São Gonçalo e Recanto de Portugal",
        "system": "Margem do Canal São Gonçalo (Estrada do Engenho)",
        "recurrence_label": "1 vez a cada ~5 anos (mai/2024)",
        "recurrence_score": 3,
        "typical_depth_cm": 100,
        "max_depth_cm": 120,
        "typical_duration": "7 dias (mai/2024)",
        "peak_months": "Maio a outubro",
        "dominant_mechanism": "lagunar_e_canal",
        "sim_flood_threshold": 0.42,
        "sim_rain_threshold_mm": 70,
    },
    "RS_PELOTAS_SR_004_SGB": {
        "short_name": "Colina do Sol",
        "system": "Planície do Canal São Gonçalo e afluentes",
        "recurrence_label": "1 vez a cada ~5 anos (alta permanência)",
        "recurrence_score": 3,
        "typical_depth_cm": 150,
        "max_depth_cm": 150,
        "typical_duration": "15 a >30 dias para escoamento",
        "peak_months": "Maio a setembro",
        "dominant_mechanism": "lagunar_e_canal",
        "sim_flood_threshold": 0.48,
        "sim_rain_threshold_mm": 65,
    },
    "RS_PELOTAS_SR_002_SGB": {
        "short_name": "Centro — Rua Afonso Arinos",
        "system": "Planície do Canal São Gonçalo e afluentes",
        "recurrence_label": "1 registro nos últimos 5 anos (set/2024)",
        "recurrence_score": 2,
        "typical_depth_cm": 100,
        "max_depth_cm": 120,
        "typical_duration": "Horas antes do escoamento",
        "peak_months": "Maio a setembro",
        "dominant_mechanism": "pluvial_e_canal",
        "sim_flood_threshold": 0.58,
        "sim_rain_threshold_mm": 55,
    },
    "RS_PELOTAS_SR_001_SGB": {
        "short_name": "Centro — Rua João Manoel",
        "system": "Planície do Canal São Gonçalo e afluentes",
        "recurrence_label": "1 registro nos últimos 5 anos (set/2024)",
        "recurrence_score": 2,
        "typical_depth_cm": 35,
        "max_depth_cm": 60,
        "typical_duration": "Horas antes do escoamento",
        "peak_months": "Maio a setembro",
        "dominant_mechanism": "pluvial_e_canal",
        "sim_flood_threshold": 0.62,
        "sim_rain_threshold_mm": 60,
    },
    "RS_PELOTAS_SR_011_SGB": {
        "short_name": "Bairro Porto (Tv. Um)",
        "system": "Planície do Canal São Gonçalo e afluentes",
        "recurrence_label": "1 registro nos últimos 5 anos (set/2024)",
        "recurrence_score": 2,
        "typical_depth_cm": 30,
        "max_depth_cm": 50,
        "typical_duration": "Horas antes do escoamento",
        "peak_months": "Maio a setembro",
        "dominant_mechanism": "lagunar_e_canal",
        "sim_flood_threshold": 0.65,
        "sim_rain_threshold_mm": 65,
    },
}

# 8 abrigos provisórios oficiais citados literalmente no protocolo Atlas RS-F-4314407-13214-20240514
# Coordenadas de referência aproximadas pelo endereço oficial (geocodificação exata a validar).
MAY2024_SHELTERS = [
    {
        "name": "Z3 — Salão Paroquial João Paulo II",
        "address": "Colônia de Pescadores Z3",
        "families": 38,
        "people": 157,
        "lat": -31.6995,
        "lon": -52.1568,
        "geocoding_status": "aproximada_por_localidade",
    },
    {
        "name": "Laranjal — Escola Edmar Fetter",
        "address": "Rua Cinco, nº 100 — Laranjal",
        "families": 38,
        "people": 155,
        "lat": -31.7638,
        "lon": -52.2385,
        "geocoding_status": "aproximada_por_endereco",
    },
    {
        "name": "ESEF / UFPel",
        "address": "Rua Luís de Camões, 625 — Três Vendas",
        "families": 45,
        "people": 119,
        "lat": -31.7453,
        "lon": -52.3376,
        "geocoding_status": "aproximada_por_endereco",
    },
    {
        "name": "IFSul — CAVG",
        "address": "Av. Ildefonso Simões Lopes, 2791 — Três Vendas",
        "families": 47,
        "people": 116,
        "lat": -31.7145,
        "lon": -52.3137,
        "geocoding_status": "aproximada_por_endereco",
    },
    {
        "name": "AABB Pelotas",
        "address": "Rua Alberto Rosa, nº 580 — Porto",
        "families": 37,
        "people": 101,
        "lat": -31.7782,
        "lon": -52.3372,
        "geocoding_status": "aproximada_por_endereco",
    },
    {
        "name": "Cenáculo",
        "address": "Av. Dom Joaquim, 1618 — Três Vendas/Centro",
        "families": 13,
        "people": 47,
        "lat": -31.7519,
        "lon": -52.3340,
        "geocoding_status": "aproximada_por_endereco",
    },
    {
        "name": "Santa Teresinha Futebol Clube",
        "address": "Rua Santo Antônio, 86 — Três Vendas",
        "families": 6,
        "people": 23,
        "lat": -31.7410,
        "lon": -52.3472,
        "geocoding_status": "aproximada_por_endereco",
    },
    {
        "name": "Exército de Salvação",
        "address": "Av. Fernando Osório, 6745 — Três Vendas",
        "families": 6,
        "people": 23,
        "lat": -31.7165,
        "lon": -52.3452,
        "geocoding_status": "aproximada_por_endereco",
    },
]

# Estações e pontos de referência hidrológicos/meteorológicos
KEY_POINTS = [
    {
        "id": "hidrosens_laranjal",
        "type": "sensor",
        "name": "HidroSens — Trapiche Laranjal (Canal 2544062)",
        "lat": -31.772312,
        "lon": -52.224984,
        "source": "ThingSpeak / HidroSens UFPel & Agência Lagoa Mirim",
        "note": "Coordenada oficial do canal ThingSpeak. Leituras brutas disponíveis em mai/2024 (25.974 registros); unidade e datum pendentes.",
    },
    {
        "id": "hidrosens_saogoncalo",
        "type": "sensor",
        "name": "HidroSens — Estação Anglo / Canal São Gonçalo (Canal 2541390)",
        "lat": -31.7812,
        "lon": -52.3237,
        "source": "ThingSpeak / HidroSens UFPel & Agência Lagoa Mirim",
        "note": "Coordenada aproximada do Campus Anglo/UFPel (metadado ThingSpeak veio zerado). 116.967 leituras brutas em mai/2024; unidade/datum pendentes.",
    },
    {
        "id": "era5_urban_point",
        "type": "meteo",
        "name": "Ponto de Grade ERA5 — Pelotas Urbano",
        "lat": -31.77,
        "lon": -52.34,
        "source": "ERA5 via Open-Meteo (1990–2025)",
        "note": "Ponto consultado para séries diárias de precipitação, ET0 e vento (13.149 dias). Representa grade regional, não pluviômetro pontual.",
    },
    {
        "id": "barragem_santa_barbara",
        "type": "water_infra",
        "name": "Barragem Santa Bárbara (Abastecimento / Seca)",
        "lat": -31.7285,
        "lon": -52.3855,
        "source": "Protocolo Atlas 2020 / SANEP",
        "note": "Ponto crítico de abastecimento urbano citado no protocolo de estiagem de 2020 (intervenções emergenciais do SANEP).",
    },
    {
        "id": "zona_rural_seca",
        "type": "rural_hotspot",
        "name": "Zona Rural de Pelotas (Estiagem e Estradas/Pontes)",
        "lat": -31.565,
        "lon": -52.455,
        "source": "Atlas Digital (2016, 2020, 2022, 2023, 2025)",
        "note": "Recorrência de desabastecimento por seca (caminhões-pipa SANEP/EMATER) e danos severos em pontes, estradas vicinais e UBS Gruppelli em chuvas intensas.",
    },
]


def clean_num(val: Any) -> float | None:
    if val is None or pd.isna(val):
        return None
    f = float(val)
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def compute_centroid(geom: dict[str, Any]) -> tuple[float, float]:
    pts: list[list[float]] = []

    def walk(coords: Any) -> None:
        if isinstance(coords, list) and coords:
            if isinstance(coords[0], (int, float)):
                pts.append(coords)
            else:
                for c in coords:
                    walk(c)

    walk(geom.get("coordinates", []))
    if not pts:
        return (-31.77, -52.34)
    lon = sum(p[0] for p in pts) / len(pts)
    lat = sum(p[1] for p in pts) / len(pts)
    return (round(lat, 6), round(lon, 6))


def build_sectors() -> dict[str, Any]:
    with open(DATA_RAW / "sgb_risco_2025.geojson", encoding="utf-8") as f:
        sgb_geo = json.load(f)

    csv_df = pd.read_csv(DATA_PROC / "setores_risco_sgb_2025.csv")
    area_map = {
        row["num_setor"]: {
            "area_km2": round(float(row["area_km2"]), 4),
            "fraction_inside_municipality": round(float(row["fraction_inside_municipality"]), 4),
        }
        for _, row in csv_df.iterrows()
    }

    enriched_features = []
    sectors_table = []

    for feat in sgb_geo["features"]:
        props = feat["properties"]
        sector_id = str(props["num_setor"]).strip()
        cur = SECTOR_CURATION.get(sector_id, {})
        lat, lon = compute_centroid(feat["geometry"])
        area_info = area_map.get(sector_id, {"area_km2": None, "fraction_inside_municipality": None})

        interventions = [
            re.sub(r"^\d+\.\s*", "", line.strip())
            for line in str(props.get("sug_interv") or "").splitlines()
            if line.strip()
        ]

        record = {
            "id": sector_id,
            "short_name": cur.get("short_name", str(props.get("local", "")).strip()),
            "local": str(props.get("local", "")).strip(),
            "date": str(props.get("data_setor", "")).strip(),
            "risk_level": str(props.get("grau_risco", "")).strip(),
            "vulnerability": str(props.get("grau_vulne", "")).strip(),
            "typology": str(props.get("tipolo_g1", "Inundação")).strip(),
            "cobrade": str(props.get("cobrade_01", "")).strip(),
            "dwellings": int(props.get("num_domi") or 0),
            "buildings": int(props.get("num_edif") or 0),
            "people_estimated": int(props.get("num_pess") or 0),
            "area_km2": area_info["area_km2"],
            "fraction_inside_municipality": area_info["fraction_inside_municipality"],
            "centroid": [lat, lon],
            "description": str(props.get("descricao") or "").strip(),
            "interventions": interventions,
            "system": cur.get("system", "Sistema hídrico de Pelotas"),
            "recurrence_label": cur.get("recurrence_label", "Ver descrição SGB"),
            "recurrence_score": cur.get("recurrence_score", 2),
            "typical_depth_cm": cur.get("typical_depth_cm", 40),
            "max_depth_cm": cur.get("max_depth_cm", 80),
            "typical_duration": cur.get("typical_duration", "Variável"),
            "peak_months": cur.get("peak_months", "Maio a setembro"),
            "dominant_mechanism": cur.get("dominant_mechanism", "pluvial_e_canal"),
            "sim_flood_threshold": cur.get("sim_flood_threshold", 0.5),
            "sim_rain_threshold_mm": cur.get("sim_rain_threshold_mm", 55),
        }
        sectors_table.append(record)

        enriched_features.append(
            {
                "type": "Feature",
                "geometry": feat["geometry"],
                "properties": {
                    k: v
                    for k, v in record.items()
                    if k not in ("description", "interventions")
                },
            }
        )

    sectors_table.sort(key=lambda s: (-s["recurrence_score"], -s["people_estimated"]))
    return {
        "geojson": {"type": "FeatureCollection", "features": enriched_features},
        "items": sectors_table,
    }


def build_events() -> list[dict[str, Any]]:
    ev_all = pd.read_csv(DATA_PROC / "eventos_pelotas.csv")
    ev_env = pd.read_csv(DATA_PROC / "ambiental" / "eventos_pelotas_ambiente_impactos.csv")
    env_by_proto = ev_env.set_index("Protocolo_S2iD").to_dict(orient="index")

    events = []
    for _, row in ev_all.iterrows():
        proto = str(row["Protocolo_S2iD"])
        env = env_by_proto.get(proto, {})
        sectors_raw = "" if pd.isna(row.get("Setores Censitários")) else str(row.get("Setores Censitários"))
        sector_codes = [s.strip() for s in sectors_raw.split(",") if s.strip()]

        events.append(
            {
                "protocol": proto,
                "event_date": str(row["event_date"]),
                "reported_date": str(row["reported_date"]),
                "year": int(row["year"]),
                "month": int(row["month"]),
                "cobrade": str(row["cobrade"]),
                "type": str(row["descricao_tipologia"]),
                "group": str(row["grupo_de_desastre"]),
                "status": str(row["Status"]),
                "all_human_zero": bool(row["all_human_fields_zero"]),
                "census_sectors_count": len(sector_codes),
                "human": {
                    "mortos": int(row["DH_MORTOS"] or 0),
                    "feridos": int(row["DH_FERIDOS"] or 0),
                    "enfermos": int(row["DH_ENFERMOS"] or 0),
                    "desabrigados": int(row["DH_DESABRIGADOS"] or 0),
                    "desalojados": int(row["DH_DESALOJADOS"] or 0),
                    "desaparecidos": int(row["DH_DESAPARECIDOS"] or 0),
                    "afetados_seca": int(row["DH_AFETADOS_SECA_ESTIAGEM"] or 0),
                    "total_diretos_fonte": int(row["DH_total_danos_humanos_diretos"] or 0),
                    "outros_afetados": int(row["DH_OUTROS AFETADOS"] or 0),
                },
                "material": {
                    "hab_danificadas": int(row["DM_Uni Habita Danificadas"] or 0),
                    "hab_destruidas": int(row["DM_Uni Habita Destruidas"] or 0),
                    "saude_danificadas": int(row["DM_Inst Saúde Danificadas"] or 0),
                    "ensino_danificadas": int(row["DM_Inst Ensino Danificadas"] or 0),
                    "obras_danificadas": int(row["DM_Obras de Infra Danificadas"] or 0),
                    "obras_destruidas": int(row["DM_Obras de Infra Destruidas"] or 0),
                    "valor_danos_materiais_brl": round(float(row["DM_total_danos_materiais"] or 0.0), 2),
                },
                "economic": {
                    "publico_brl": round(float(row["PEPL_total_publico"] or 0.0), 2),
                    "privado_brl": round(float(row["PEPR_total_privado"] or 0.0), 2),
                    "total_brl": round(float(row["PE_PLePR"] or 0.0), 2),
                },
                "descriptions": {
                    "human": "" if pd.isna(row.get("DH_Descricao")) else str(row["DH_Descricao"]).strip(),
                    "material": "" if pd.isna(row.get("DM_Descricao")) else str(row["DM_Descricao"]).strip(),
                    "public": "" if pd.isna(row.get("PEPL_Descricao")) else str(row["PEPL_Descricao"]).strip(),
                    "private": "" if pd.isna(row.get("PEPR_Descricao")) else str(row["PEPR_Descricao"]).strip(),
                },
                "env": {
                    "rain_prev_1d_mm": clean_num(env.get("rain_prev_1d_mm")),
                    "rain_prev_3d_mm": clean_num(env.get("rain_prev_3d_mm")),
                    "rain_prev_7d_mm": clean_num(env.get("rain_prev_7d_mm")),
                    "rain_prev_30d_mm": clean_num(env.get("rain_prev_30d_mm")),
                    "rain_prev_90d_mm": clean_num(env.get("rain_prev_90d_mm")),
                    "balance_prev_30d_mm": clean_num(env.get("balance_prev_30d_mm")),
                    "balance_prev_90d_mm": clean_num(env.get("balance_prev_90d_mm")),
                    "balance_prev_180d_mm": clean_num(env.get("balance_prev_180d_mm")),
                    "rain_90d_anomaly_pct": clean_num(env.get("rain_prev_90d_anomaly_pct_descriptive")),
                    "wind_prev_1d_max_ms": clean_num(env.get("wind_prev_1d_max_ms")),
                    "poa_rain_prev_30d_mm": clean_num(env.get("porto_alegre_point_rain_prev_30d_mm_descriptive")),
                },
            }
        )

    events.sort(key=lambda e: e["event_date"])
    return events


def build_climate_and_seasonality(events: list[dict[str, Any]]) -> dict[str, Any]:
    df = pd.read_csv(DATA_PROC / "ambiental" / "era5_pelotas_diario.csv")
    df["dt"] = pd.to_datetime(df["date"])
    df["year"] = df["dt"].dt.year
    df["month"] = df["dt"].dt.month
    df["balance_day"] = df["precipitation_sum"] - df["et0_fao_evapotranspiration"]
    df["rain_3d"] = df["precipitation_sum"].rolling(3, min_periods=1).sum()
    df["balance_90d"] = df["balance_day"].rolling(90, min_periods=90).sum()

    # Sazonalidade mensal 1990–2025 (36 anos)
    monthly_totals = df.groupby(["year", "month"], as_index=False).agg(
        rain_mm=("precipitation_sum", "sum"),
        et0_mm=("et0_fao_evapotranspiration", "sum"),
        extreme_days_35=("precipitation_sum", lambda s: int((s >= 35).sum())),
        extreme_3d_70=("rain_3d", lambda s: int((s >= 70).sum())),
        wind_max=("wind_speed_10m_max", "max"),
    )

    month_names = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
    ev_by_month_water = [0] * 12
    ev_by_month_dry = [0] * 12
    ev_by_month_wind = [0] * 12
    for ev in events:
        idx = ev["month"] - 1
        if "Seca" in ev["type"] or "Estiagem" in ev["type"]:
            ev_by_month_dry[idx] += 1
        elif "Vendaval" in ev["type"] or "Ciclone" in ev["type"]:
            ev_by_month_wind[idx] += 1
        else:
            ev_by_month_water[idx] += 1

    seasonality = []
    for m in range(1, 13):
        sub = monthly_totals[monthly_totals["month"] == m]
        seasonality.append(
            {
                "month": m,
                "label": month_names[m - 1],
                "mean_rain_mm": round(float(sub["rain_mm"].mean()), 1),
                "p90_rain_mm": round(float(sub["rain_mm"].quantile(0.90)), 1),
                "mean_et0_mm": round(float(sub["et0_mm"].mean()), 1),
                "mean_balance_mm": round(float((sub["rain_mm"] - sub["et0_mm"]).mean()), 1),
                "extreme_days_rate_pct": round(float((sub["extreme_days_35"] > 0).mean() * 100), 1),
                "events_water": ev_by_month_water[m - 1],
                "events_dry": ev_by_month_dry[m - 1],
                "events_wind": ev_by_month_wind[m - 1],
            }
        )

    # Série mensal 2015–2025: chuva mensal + balanço climático 90d no fim de cada mês
    df_recent = df[df["year"] >= 2015].copy()
    df_recent["ym"] = df_recent["dt"].dt.strftime("%Y-%m")
    monthly_series = []
    for ym, grp in df_recent.groupby("ym"):
        last_b90 = grp["balance_90d"].dropna()
        monthly_series.append(
            {
                "ym": ym,
                "rain_mm": round(float(grp["precipitation_sum"].sum()), 1),
                "et0_mm": round(float(grp["et0_fao_evapotranspiration"].sum()), 1),
                "balance_90d_mm": round(float(last_b90.iloc[-1]), 1) if len(last_b90) else None,
                "max_daily_rain_mm": round(float(grp["precipitation_sum"].max()), 1),
                "max_wind_ms": round(float(grp["wind_speed_10m_max"].max()), 1),
            }
        )

    # Série diária detalhada de Abril–Maio 2024 (para reconstrução da grande cheia)
    may24 = df[(df["date"] >= "2024-04-20") & (df["date"] <= "2024-05-31")]
    may24_daily = [
        {
            "date": str(r["date"]),
            "rain_mm": round(float(r["precipitation_sum"]), 1),
            "et0_mm": round(float(r["et0_fao_evapotranspiration"]), 2),
            "wind_ms": round(float(r["wind_speed_10m_max"]), 2),
            "wind_dir_deg": int(r["wind_direction_10m_dominant"]),
            "balance_90d_mm": round(float(r["balance_90d"]), 1) if pd.notna(r["balance_90d"]) else None,
        }
        for _, r in may24.iterrows()
    ]

    return {
        "era5_span": {"start": str(df["date"].min()), "end": str(df["date"].max()), "days": int(len(df))},
        "seasonality": seasonality,
        "monthly_2015_2025": monthly_series,
        "may2024_daily": may24_daily,
    }


def build_hidrosens() -> dict[str, Any]:
    df = pd.read_csv(DATA_PROC / "ambiental" / "hidrosens_horario.csv")
    with open(REPORTS / "ambiental" / "qualidade_hidrosens.json", encoding="utf-8") as f:
        quality = json.load(f)

    # Agrupar de 3 em 3 horas para manter o gráfico fluido e leve, preservando picos/medianas
    channels: dict[str, list[dict[str, Any]]] = {}
    for ch_id, grp in df.groupby("channel"):
        grp = grp.sort_values("timestamp").copy()
        grp["dt"] = pd.to_datetime(grp["timestamp"])
        # Reamostragem 3h por mediana das medianas horárias (sem imputar lacunas)
        grp_3h = (
            grp.set_index("dt")[["field1", "field2"]]
            .resample("3h")
            .median()
            .reset_index()
        )
        rows = []
        for _, r in grp_3h.iterrows():
            f1 = clean_num(r["field1"])
            f2 = clean_num(r["field2"])
            rows.append(
                {
                    "ts": r["dt"].strftime("%Y-%m-%d %H:%M"),
                    "field1": round(f1, 2) if f1 is not None else None,
                    "field2": round(f2, 2) if f2 is not None else None,
                }
            )
        channels[str(ch_id)] = rows

    return {"quality": quality, "series_3h": channels}


def build_model_diagnostics() -> dict[str, Any]:
    pred_env = pd.read_csv(REPORTS / "ambiental" / "predicoes_pelotas.csv")
    met_env = pd.read_csv(REPORTS / "ambiental" / "metricas_impactos.csv")

    # Recorte zeros_declarados (principal)
    p_main = pred_env[pred_env["zero_policy"] == "zeros_declarados"].copy()
    preds = [
        {
            "group": str(r["group"]),
            "target": str(r["target"]),
            "model": str(r["model"]),
            "protocol": str(r["protocol"]),
            "date": str(r["date"]),
            "declared": round(float(r["declared"]), 1),
            "estimated": round(float(r["estimated"]), 1),
        }
        for _, r in p_main.iterrows()
    ]

    m_main = met_env[
        (met_env["zero_policy"] == "zeros_declarados")
        & (met_env["scope"].str.lower() == "pelotas")
    ].copy()
    metrics_pelotas = [
        {
            "group": str(r["group"]),
            "target": str(r["target"]),
            "model": str(r["model"]),
            "n": int(r["n"]),
            "mae": round(float(r["mae_people"]), 1),
            "bias": round(float(r["bias_people"]), 1),
        }
        for _, r in m_main.iterrows()
    ]

    return {
        "predictions_pelotas": preds,
        "metrics_pelotas": metrics_pelotas,
    }


def main() -> None:
    with open(DATA_RAW / "pelotas_limite.geojson", encoding="utf-8") as f:
        boundary = json.load(f)
    with open(REPORTS / "auditoria.json", encoding="utf-8") as f:
        auditoria = json.load(f)
    with open(REPORTS / "territorio.json", encoding="utf-8") as f:
        territorio = json.load(f)

    sectors = build_sectors()
    events = build_events()
    climate = build_climate_and_seasonality(events)
    hidrosens = build_hidrosens()
    diagnostics = build_model_diagnostics()

    bundle = {
        "meta": {
            "project": "NEXO — Inteligência Preventiva Territorial",
            "municipality": "Pelotas",
            "uf": "RS",
            "ibge_code": "4314407",
            "immediate_region": "430009",
            "intermediate_region": "4302",
            "population_2022": 325685,
            "area_km2_2022": 1608.78,
            "population_2010": 328275,
            "center": [-31.745, -52.315],
            "generated_at": "2026-12-12",
            "validation_status": "experimental",
        },
        "auditoria": auditoria,
        "territorio": territorio,
        "boundary_geojson": boundary,
        "sgb_sectors": sectors,
        "shelters_may2024": MAY2024_SHELTERS,
        "key_points": KEY_POINTS,
        "events": events,
        "climate": climate,
        "hidrosens": hidrosens,
        "diagnostics": diagnostics,
    }

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(bundle, f, ensure_ascii=False, separators=(",", ":"))

    size_kb = OUT_FILE.stat().st_size / 1024
    print(f"OK: gerado {OUT_FILE} ({size_kb:.1f} KB)")
    print(
        f"  Setores SGB: {len(sectors['items'])} | Eventos Atlas: {len(events)} | "
        f"Sazonalidade: {len(climate['seasonality'])} meses | "
        f"Série mensal 2015-2025: {len(climate['monthly_2015_2025'])} pontos"
    )


if __name__ == "__main__":
    main()
