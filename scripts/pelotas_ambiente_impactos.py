#!/usr/bin/env python3
"""Cruza reanálise e sensores públicos com impactos declarados no Atlas.

python scripts/pelotas_ambiente_impactos.py --download  # aquisição e análise
python scripts/pelotas_ambiente_impactos.py             # snapshots locais

Dados ambientais históricos não são previsões emitidas antes dos eventos.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from pyproj import Transformer
from shapely import transform, unary_union
from shapely.geometry import shape
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/pelotas/ambiental"
OUT = ROOT / "data/processed/pelotas/ambiental"
REPORT = ROOT / "reports/pelotas/ambiental"
PELOTAS = 4314407
WATER = {12100, 12200, 12300, 13214}
DRY = {14110, 14120}
ENV_RAIN = ["rain_prev_1d_mm", "rain_prev_3d_mm", "rain_prev_7d_mm", "rain_prev_30d_mm"]
ENV_DRY = ["rain_prev_30d_mm", "rain_prev_90d_mm", "rain_prev_180d_mm", "balance_prev_90d_mm"]
TERRITORY = ["population_2010", "area_km2_2010", "density_2010"]


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def snapshot(name, url, params, download):
    path = RAW / name
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = path.with_suffix(path.suffix + ".manifest.json")
    if path.exists():
        if not meta.exists():
            raise ValueError(f"Snapshot sem manifesto: {path}")
        old = json.loads(meta.read_text())
        if hashlib.sha256(path.read_bytes()).hexdigest() != old["sha256"]:
            raise ValueError(f"SHA-256 divergente: {path}")
    else:
        if not download:
            raise FileNotFoundError(f"Fonte ausente: {path}. Execute com --download.")
        for attempt in range(5):
            response = requests.get(url, params=params, timeout=(15, 90))
            if response.status_code != 429 or attempt == 4:
                break
            time.sleep(30)
        response.raise_for_status()
        if path.suffix == ".json":
            response.json()
        path.write_bytes(response.content)
        write_json(meta, {"file": str(path.relative_to(ROOT)), "url": response.url,
                         "retrieved_at": datetime.now(timezone.utc).isoformat(),
                         "sha256": hashlib.sha256(response.content).hexdigest(), "bytes": len(response.content)})
    return json.loads(path.read_text()) if path.suffix == ".json" else path


def weather_params(lat, lon, start, end):
    return {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
            "daily": "precipitation_sum,et0_fao_evapotranspiration,wind_speed_10m_max,wind_direction_10m_dominant",
            "models": "era5", "timezone": "America/Sao_Paulo", "wind_speed_unit": "ms"}


def region_points(territory, download):
    project = Transformer.from_crs(4326, 31982, always_xy=True).transform
    unproject = Transformer.from_crs(31982, 4326, always_xy=True).transform
    def get(row):
        mid = int(row.municipality_id)
        source = snapshot(f"limites/{mid}.json", f"https://servicodados.ibge.gov.br/api/v3/malhas/municipios/{mid}",
                          {"formato": "application/vnd.geo+json", "qualidade": "minima"}, download)
        geom = unary_union([transform(shape(f["geometry"]), project, interleaved=False) for f in source["features"]])
        centroid = transform(geom.centroid, unproject, interleaved=False)
        # Pelotas usa o ponto urbano explícito da reconstrução local.
        lat, lon = (-31.77, -52.34) if mid == PELOTAS else (round(centroid.y, 5), round(centroid.x, 5))
        return {"municipality_id": mid, "municipality": row.municipality, "query_latitude": lat,
                "query_longitude": lon, "point_method": "ponto_urbano" if mid == PELOTAS else "centroide_municipal"}
    with ThreadPoolExecutor(max_workers=3) as pool:
        points = pd.DataFrame(pool.map(get, territory.itertuples(index=False)))
    points.to_csv(OUT / "pontos_meteorologicos.csv", index=False)
    return points


def daily_frame(source):
    daily = pd.DataFrame(source["daily"])
    daily["date"] = pd.to_datetime(daily.pop("time"))
    daily = daily.set_index("date").sort_index()
    assert daily.index.is_unique
    expected = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    assert daily.index.equals(expected)
    return daily


def environmental_features(daily):
    frame = pd.DataFrame(index=daily.index)
    rain = daily.precipitation_sum
    for days in [1, 3, 7, 30, 90, 180]:
        # d-1 e anteriores; jamais chuva do restante do dia do evento.
        frame[f"rain_prev_{days}d_mm"] = rain.shift(1).rolling(days, min_periods=days).sum()
    balance = rain - daily.et0_fao_evapotranspiration
    for days in [30, 90, 180]:
        frame[f"balance_prev_{days}d_mm"] = balance.shift(1).rolling(days, min_periods=days).sum()
    frame["rain_event_day_mm_retrospective"] = rain
    frame["wind_prev_1d_max_ms"] = daily.wind_speed_10m_max.shift(1)
    frame["wind_prev_1d_direction_deg"] = daily.wind_direction_10m_dominant.shift(1)
    return frame


def region_weather(points, download):
    def get(row):
        mid = int(row.municipality_id)
        if mid == PELOTAS:
            name, start = "era5_pelotas_daily.json", "1990-01-01"
        else:
            name, start = f"era5_regiao/{mid}.json", "2012-01-01"
        was_cached = (RAW / name).exists()
        source = snapshot(name, "https://archive-api.open-meteo.com/v1/archive",
                          weather_params(row.query_latitude, row.query_longitude, start, "2025-12-31"), download)
        if not was_cached:
            time.sleep(12)
        daily = daily_frame(source)
        quality = {"municipality_id": mid, "query_latitude": row.query_latitude, "query_longitude": row.query_longitude,
                   "grid_latitude": source["latitude"], "grid_longitude": source["longitude"],
                   "days": len(daily), "first_date": str(daily.index.min().date()), "last_date": str(daily.index.max().date()),
                   "rain_missing": int(daily.precipitation_sum.isna().sum()),
                   "et0_missing": int(daily.et0_fao_evapotranspiration.isna().sum()),
                   "timezone": source["timezone"], "units": source["daily_units"]}
        return mid, daily, environmental_features(daily), quality
    # A API pública limita o uso: poucas consultas simultâneas e snapshots reutilizados.
    with ThreadPoolExecutor(max_workers=1) as pool:
        results = list(pool.map(get, points.itertuples(index=False)))
    write_json(REPORT / "qualidade_meteorologia.json", [r[3] for r in results])
    return {mid: (daily, features) for mid, daily, features, _ in results}


def hydro(download):
    frames, manifest = [], []
    for channel in [2541390, 2544062]:
        # Um dia evita o limite de 8.000 leituras; a média é calculada localmente,
        # pois a agregação do servidor pode tratar NaN como zero.
        def get(day):
            name = f"hidrosens_diario/{channel}_{day:%Y%m%d}.json"
            source = snapshot(name, f"https://api.thingspeak.com/channels/{channel}/feeds.json",
                              {"start": day.strftime("%Y-%m-%d 00:00:00"),
                               "end": (day + pd.Timedelta(days=1)).strftime("%Y-%m-%d 00:00:00"),
                               "results": 8000}, download)
            feeds = source.get("feeds", [])
            if len(feeds) >= 8000:
                raise ValueError(f"Consulta possivelmente truncada: {name}; subdividir o dia.")
            return source
        with ThreadPoolExecutor(max_workers=2) as pool:
            sources = list(pool.map(get, pd.date_range("2024-05-08", "2024-05-31")))
        records = [row for s in sources for row in s.get("feeds", [])]
        if not records:
            manifest.append({"channel": channel, "rows": 0})
            continue
        frame = pd.DataFrame(records).drop_duplicates("entry_id")
        frame["timestamp"] = pd.to_datetime(frame.created_at, utc=True)
        frame = frame.set_index("timestamp").sort_index()
        for field in ["field1", "field2"]:
            frame[field] = pd.to_numeric(frame[field], errors="coerce")
        hourly = frame[["field1", "field2"]].resample("h").median()
        hourly["valid_field1_readings"] = frame.field1.resample("h").count()
        hourly["valid_field2_readings"] = frame.field2.resample("h").count()
        hourly["channel"] = channel
        hourly["units_status"] = "unidade_e_referencia_vertical_pendentes"
        frames.append(hourly.reset_index())
        meta = sources[-1].get("channel", {})
        gaps = frame.index.to_series().diff().dt.total_seconds()
        manifest.append({"channel": channel, "name": meta.get("name"), "description": meta.get("description"),
                         "field1": meta.get("field1"), "field2": meta.get("field2"),
                         "raw_rows": len(frame), "first_utc": str(frame.index.min()), "last_utc": str(frame.index.max()),
                         "hours": len(hourly), "hours_with_field2": int(hourly.field2.notna().sum()),
                         "largest_gap_hours": float(gaps.max() / 3600),
                         "field1_range_raw": [float(frame.field1.min()), float(frame.field1.max())],
                         "field2_range_raw": [float(frame.field2.min()), float(frame.field2.max())],
                         "quantitative_flood_model_status": "bloqueado_sem_unidade_datum_e_controle_de_qualidade"})
    full = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    full.to_csv(OUT / "hidrosens_horario.csv", index=False)
    write_json(REPORT / "qualidade_hidrosens.json", manifest)
    return full


def cross_events(weather, territory, hydro_frame, upstream):
    atlas = pd.read_csv(ROOT / "data/raw/pelotas/atlas.csv", sep=";", encoding="cp1252", low_memory=False)
    atlas = atlas[atlas.Cod_IBGE_Mun.isin(territory.municipality_id) & atlas.Cod_Cobrade.isin(WATER | DRY)].copy()
    atlas["date"] = pd.to_datetime(atlas.Data_Evento, format="%d/%m/%Y")
    atlas["reported_date"] = pd.to_datetime(atlas.Data_Registro, format="%d/%m/%Y")
    assert atlas.Protocolo_S2iD.is_unique
    humans = [c for c in atlas if c.startswith("DH_") and c != "DH_Descricao"]
    atlas["all_human_fields_zero"] = atlas[humans].eq(0).all(axis=1)
    rows = []
    for _, event in atlas.iterrows():
        mid = int(event.Cod_IBGE_Mun)
        _, features = weather[mid]
        if event.date not in features.index:
            continue
        numeric = features.loc[event.date].to_dict()
        rows.append(event.to_dict() | numeric | {"municipality_id": mid,
                    "hazard_group": "seca" if event.Cod_Cobrade in DRY else "chuva_inundacao",
                    "census_sector_count": len(set(re.findall(r"\b\d{15}\b", str(event["Setores Censitários"])))),
                    "weather_available_before_event_operationally": False,
                    "water_level_m": None, "predicted_exposed_population": None})
    result = pd.DataFrame(rows).merge(territory[["municipality_id"] + TERRITORY], on="municipality_id", validate="many_to_one")
    result["month"] = result.date.dt.month.astype(str)
    result["cobrade"] = result.Cod_Cobrade.astype(str)
    local = result[result.municipality_id.eq(PELOTAS)].copy()
    # Referência climatológica é apenas descritiva: contém anos futuros em
    # relação aos eventos antigos e nunca entra nas features dos modelos.
    local_daily, local_features = weather[PELOTAS]
    for days in [90, 180]:
        col = f"rain_prev_{days}d_mm"
        ref = local_features.loc["1991-01-01":"2020-12-31", col]
        means = ref.groupby(ref.index.month).mean()
        local[f"rain_prev_{days}d_monthly_ref_mm"] = local.date.dt.month.map(means)
        local[f"rain_prev_{days}d_anomaly_pct_descriptive"] = 100 * (local[col] / local[f"rain_prev_{days}d_monthly_ref_mm"] - 1)
    for days in [7, 30]:
        rain_up = upstream.precipitation_sum.shift(1).rolling(days, min_periods=days).sum()
        local[f"porto_alegre_point_rain_prev_{days}d_mm_descriptive"] = local.date.map(rain_up)
    # Só uma ocorrência municipal tem sobreposição com estes sensores.
    # Campos brutos preservados; não se convertem a metros nem alimentam o ML.
    for channel, field, prefix in [(2541390, "field2", "sg_field2"), (2544062, "field1", "laranjal_field1")]:
        sensor = hydro_frame[hydro_frame.channel.eq(channel)].copy()
        sensor.index = pd.to_datetime(sensor.timestamp, utc=True)
        for idx, event in local.iterrows():
            t0 = event.date.tz_localize("America/Sao_Paulo").tz_convert("UTC")
            recent = sensor.loc[(sensor.index >= t0 - pd.Timedelta(hours=24)) & (sensor.index < t0), field].dropna()
            local.loc[idx, f"{prefix}_hours_prev24"] = len(recent)
            local.loc[idx, f"{prefix}_last_raw"] = recent.iloc[-1] if len(recent) else np.nan
            # Variação entre leituras separadas por exatamente 24h.
            if len(recent):
                previous_time = recent.index[-1] - pd.Timedelta(hours=24)
                prev = sensor.loc[previous_time, field] if previous_time in sensor.index else np.nan
                local.loc[idx, f"{prefix}_change_24h_raw"] = recent.iloc[-1] - prev
    local.to_csv(OUT / "eventos_pelotas_ambiente_impactos.csv", index=False)
    result.to_csv(OUT / "eventos_regiao_ambiente_impactos.csv", index=False)
    local_daily.to_csv(OUT / "era5_pelotas_diario.csv")
    return result, local


def fit_impacts(dataset):
    metrics, predictions, splits = [], [], []
    for group, env, targets in [
        ("chuva_inundacao", ENV_RAIN, ["DH_DESABRIGADOS", "DH_DESALOJADOS", "DH_OUTROS AFETADOS"]),
        ("seca", ENV_DRY, ["DH_AFETADOS_SECA_ESTIAGEM"]),
    ]:
        initial = dataset[dataset.hazard_group.eq(group) & dataset.date.ge("2013-01-01")].copy()
        for policy in ["zeros_declarados", "excluir_todos_humanos_zero"]:
            frame = initial if policy == "zeros_declarados" else initial[~initial.all_human_fields_zero]
            frame = frame.dropna(subset=TERRITORY + env + targets)
            train = frame[(frame.date < "2022-12-01") & (frame.reported_date < "2022-12-01") & frame.municipality_id.ne(PELOTAS)]
            test = frame[frame.date.ge("2023-01-01") & frame.date.lt("2026-01-01")]
            assert len(train) and len(test)
            assert set(train.Protocolo_S2iD).isdisjoint(test.Protocolo_S2iD)
            assert not train.municipality_id.eq(PELOTAS).any()
            splits.append({"group": group, "zero_policy": policy, "train": len(train), "test": len(test),
                           "train_municipalities": int(train.municipality_id.nunique()),
                           "test_pelotas": int(test.municipality_id.eq(PELOTAS).sum())})
            for target in targets:
                rate = train[target] / train.population_2010
                rate_by_type = rate.groupby(train.cobrade).mean()
                output = {"taxa_media_por_tipo": (test.cobrade.map(rate_by_type).fillna(rate.mean()) * test.population_2010).to_numpy()}
                feature_sets = {"rf_contexto": ["cobrade", "month"] + TERRITORY,
                                "rf_contexto_ambiente": ["cobrade", "month"] + TERRITORY + env}
                for name, features in feature_sets.items():
                    prep = ColumnTransformer([("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["cobrade", "month"]),
                                              ("numeric", "passthrough", [f for f in features if f not in ["cobrade", "month"]])])
                    model = make_pipeline(prep, RandomForestRegressor(n_estimators=200, min_samples_leaf=5,
                                                                      max_depth=6, random_state=42, n_jobs=2))
                    model.fit(train[features], rate)
                    output[name] = np.maximum(0, model.predict(test[features])) * test.population_2010.to_numpy()
                for name, pred in output.items():
                    for scope, mask in {"regiao_exceto_Pelotas": test.municipality_id.ne(PELOTAS).to_numpy(),
                                        "Pelotas": test.municipality_id.eq(PELOTAS).to_numpy()}.items():
                        if not mask.any():
                            continue
                        actual = test.loc[mask, target].to_numpy()
                        metrics.append({"group": group, "zero_policy": policy, "target": target, "model": name,
                                        "scope": scope, "n": int(mask.sum()),
                                        "mae_people": float(mean_absolute_error(actual, pred[mask])),
                                        "bias_people": float(np.mean(pred[mask] - actual))})
                    for (_, event), value in zip(test[test.municipality_id.eq(PELOTAS)].iterrows(), pred[test.municipality_id.eq(PELOTAS)]):
                        predictions.append({"group": group, "zero_policy": policy, "target": target,
                                            "model": name, "protocol": event.Protocolo_S2iD, "date": str(event.date.date()),
                                            "declared": int(event[target]), "estimated": float(value)})
    pd.DataFrame(metrics).to_csv(REPORT / "metricas_impactos.csv", index=False)
    pd.DataFrame(predictions).to_csv(REPORT / "predicoes_pelotas.csv", index=False)
    write_json(REPORT / "experimento.json", {"splits": splits, "rain_features": ENV_RAIN, "dry_features": ENV_DRY,
               "territory_features": TERRITORY, "seed": 42,
               "training": "2013-01-01 a 2022-11-30, com Data_Registro anterior a 2022-12-01, excluindo Pelotas",
               "test": "2023-2025", "region": "24 municípios da região intermediária IBGE 4302",
               "model": {"n_estimators": 200, "min_samples_leaf": 5, "max_depth": 6, "response": "taxa por população de 2010"},
               "caveats": ["Reanálise usa assimilação posterior: experimento retrospectivo, sem antecedência operacional comprovada.",
                           "Acumulados terminam em d-1; não provam que d seja o início físico do episódio.",
                           "Um ponto de grade por município não representa toda a chuva municipal; centroides podem ficar longe da população.",
                           "Sem níveis históricos harmonizados ou mancha, o modelo de impacto não é modelo hidrodinâmico.",
                           "Registros municipais de uma mesma seca/enchente são correlacionados; n não é número de episódios independentes.",
                           "Atlas consolidado em 2026 pode conter revisões posteriores; classificação e mês são condições informadas.",
                           "Não comparar diretamente estas métricas com o experimento anterior, que usou outro domínio e período de treino."]})


def plot_reconstruction(weather, hydro_frame):
    daily, _ = weather[PELOTAS]
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    rain = daily.loc["2024-05-01":"2024-05-31", "precipitation_sum"]
    axes[0].bar(rain.index, rain.values, color="#2563eb", label="Chuva ERA5 no ponto de Pelotas")
    axes[0].set_ylabel("Chuva (mm/dia)")
    axes[0].legend(loc="upper left")
    if not hydro_frame.empty:
        sg = hydro_frame[hydro_frame.channel.eq(2541390)].copy()
        local_time = pd.to_datetime(sg.timestamp, utc=True).dt.tz_convert("America/Sao_Paulo").dt.tz_localize(None)
        axes[1].plot(local_time, sg.field2, color="#b45309", label="São Gonçalo: mediana horária do field2 bruto")
    axes[1].set_ylabel("Unidade bruta do sensor\n(unidade/datum pendentes)")
    axes[1].legend(loc="upper left")
    for ax in axes:
        ax.axvline(pd.Timestamp("2024-05-14"), color="#b91c1c", linestyle="--", label="Data do evento no Atlas")
        ax.grid(alpha=0.2)
    axes[0].set_title("Pelotas — reconstrução de maio de 2024; não é previsão operacional")
    fig.text(0.07, 0.015, "Linha: evento declarado em 14/05 (registro em 18/05). Impactos consolidados: 740 desabrigados e 720 desalojados.", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(REPORT / "reconstrucao_maio2024.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    for p in [RAW, OUT, REPORT]:
        p.mkdir(parents=True, exist_ok=True)
    for name, url in [
        ("embrapa_maio2024.pdf", "https://agromet.cpact.embrapa.br/estacao/boletins/Maio2024.pdf"),
        ("embrapa_janeiro2023.pdf", "https://agromet.cpact.embrapa.br/estacao/boletins/Janeiro2023.pdf"),
        ("cemaden_manual_tecnico.pdf", "https://alertasecas.cemaden.gov.br/api/manualTecnico"),
    ]:
        snapshot(name, url, {}, args.download)
    territory = pd.read_csv(ROOT / "data/processed/pelotas/territorios_rs.csv")
    territory = territory[territory.intermediate_region.eq(4302)].copy()
    points = region_points(territory, args.download)
    weather = region_weather(points, args.download)
    hydrology = hydro(args.download)
    upstream_source = snapshot("era5_porto_alegre_daily.json", "https://archive-api.open-meteo.com/v1/archive",
                               {"latitude": -30.03, "longitude": -51.23, "start_date": "1990-01-01", "end_date": "2025-12-31",
                                "daily": "precipitation_sum", "models": "era5", "timezone": "America/Sao_Paulo"}, args.download)
    dataset, local = cross_events(weather, territory, hydrology, daily_frame(upstream_source))
    fit_impacts(dataset)
    plot_reconstruction(weather, hydrology)
    write_json(REPORT / "cruzamento.json", {"local_events": len(local), "regional_events": len(dataset),
              "local_water_events": int(local.hazard_group.eq("chuva_inundacao").sum()),
              "local_dry_events": int(local.hazard_group.eq("seca").sum()),
              "hydro_event_match": "HidroSens cobre parte de maio de 2024; unidades, datum e homogeneidade ainda não confirmados.",
              "human_time_resolution": "municipio/protocolo; sem contagem horária ou diária de pessoas"})
    manifests = [json.loads(p.read_text()) for p in sorted(RAW.rglob("*.manifest.json"))]
    for item in manifests:
        if Path(item["file"]).name in ["hidrosens_2541390_202405.json", "hidrosens_2544062_202405.json"]:
            item["used_in_analysis"] = False
            item["exclusion_reason"] = "Consulta mensal agregada truncada pelo limite de 8000 leituras; substituída por snapshots diários brutos."
    write_json(REPORT / "fontes_adquiridas.json", manifests)
    print(f"Cruzamentos e testes gravados em {REPORT}")


if __name__ == "__main__":
    main()
