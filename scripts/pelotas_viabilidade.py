#!/usr/bin/env python3
"""Auditoria e experimento retrospectivo de impacto municipal, sem dados sintéticos.

Execução offline: python scripts/pelotas_viabilidade.py
Aquisição das fontes ausentes: python scripts/pelotas_viabilidade.py --download
Não prevê ocorrência, mancha ou demanda efetiva de abrigos.
"""

import argparse
import hashlib
import importlib.metadata
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely import transform, unary_union
from shapely.geometry import shape
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, median_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/pelotas"
OUT = ROOT / "data/processed/pelotas"
REPORT = ROOT / "reports/pelotas"
PELOTAS = "4314407"
WATER_CODES = {"12100", "12200", "12300", "13214"}
TARGETS = ["DH_DESABRIGADOS", "DH_OUTROS AFETADOS"]
SOURCES = {
    "atlas.csv": "https://atlasdigital.mdr.gov.br/arquivos/2026/BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.csv",
    "atlas_manual.pdf": "https://atlasdigital.mdr.gov.br/arquivos/Atlas_Digital_Desastres_Manual_Aplicacao.pdf",
    "municipios_rs.json": "https://servicodados.ibge.gov.br/api/v1/localidades/estados/43/municipios",
    "pelotas_limite.geojson": "https://servicodados.ibge.gov.br/api/v3/malhas/municipios/4314407?formato=application/vnd.geo+json&qualidade=maxima",
    "censo2022_rs.json": "https://apisidra.ibge.gov.br/values/t/4714/n6/in%20n3%2043/v/all/p/2022?formato=json",
    "censo2010_pop_rs.json": "https://apisidra.ibge.gov.br/values/t/202/n6/in%20n3%2043/v/93/p/2010/c2/0/c1/0?formato=json",
    "censo2010_area_rs.json": "https://apisidra.ibge.gov.br/values/t/1301/n6/in%20n3%2043/v/615/p/2010?formato=json",
    "sgb_risco_2025.geojson": "https://geoportal.sgb.gov.br/server/rest/services/gestaoterritorial/risco/MapServer/0/query?f=geojson&where=municipio%20%3D%20%27PELOTAS%20%28RS%29%27&outFields=*&returnGeometry=true&outSR=4326",
}


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def acquire(download):
    """Preserva proveniência anterior e verifica SHA-256 de snapshots existentes."""
    manifest = {}
    for p in sorted(RAW.glob("*manifest.json")):
        content = json.loads(p.read_text())
        for item in content if isinstance(content, list) else [content]:
            manifest[Path(item["file"]).name] = item
    for name, url in SOURCES.items():
        p = RAW / name
        acquired = None
        if not p.exists():
            if not download:
                raise FileNotFoundError(f"Fonte ausente: {p}. Execute com --download.")
            import requests
            with requests.get(url, timeout=(15, 180), stream=True) as response:
                response.raise_for_status()
                tmp = p.with_suffix(p.suffix + ".part")
                with tmp.open("wb") as f:
                    for chunk in response.iter_content(1024 * 1024):
                        f.write(chunk)
                tmp.replace(p)
            acquired = datetime.now(timezone.utc).isoformat()
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        old = manifest.get(name, {})
        if old.get("sha256") and old["sha256"] != digest:
            raise ValueError(f"SHA-256 diverge do snapshot registrado: {p}")
        manifest[name] = {
            **old, "file": str(p.relative_to(ROOT)), "url": url,
            "bytes": p.stat().st_size, "sha256": digest,
            "retrieved_at": acquired or old.get("retrieved_at"),
            "license": "Licença específica não auditada; fonte de acesso público.",
        }
    save_json(RAW / "manifest.json", [manifest[name] for name in SOURCES])


def sidra(name):
    frame = pd.DataFrame(json.loads((RAW / name).read_text())[1:])
    frame["V"] = pd.to_numeric(frame.V, errors="coerce")
    return frame


def territories():
    rows = []
    for m in json.loads((RAW / "municipios_rs.json").read_text()):
        immediate = m["regiao-imediata"]
        rows.append({"municipality_id": str(m["id"]), "municipality": m["nome"],
                     "immediate_region": str(immediate["id"]),
                     "intermediate_region": str(immediate["regiao-intermediaria"]["id"])})
    frame = pd.DataFrame(rows)
    for name, col in [("censo2010_pop_rs.json", "population_2010"),
                      ("censo2010_area_rs.json", "area_km2_2010")]:
        data = sidra(name).rename(columns={"D1C": "municipality_id", "V": col})
        frame = frame.merge(data[["municipality_id", col]], how="left", validate="one_to_one")
    census = sidra("censo2022_rs.json").pivot(index="D1C", columns="D2C", values="V")
    census = census.rename(columns={"93": "population_2022", "6318": "area_km2_2022", "614": "density_2022"})
    frame = frame.merge(census, left_on="municipality_id", right_index=True, how="left", validate="one_to_one")
    frame["density_2010"] = frame.population_2010 / frame.area_km2_2010
    frame.to_csv(OUT / "territorios_rs.csv", index=False)
    return frame


def audit_events(territory):
    data = pd.read_csv(RAW / "atlas.csv", encoding="cp1252", sep=";", low_memory=False)
    original_columns = len(data.columns)
    data["municipality_id"] = data.Cod_IBGE_Mun.astype("Int64").astype(str)
    data["cobrade"] = data.Cod_Cobrade.astype("Int64").astype(str)
    data["event_date"] = pd.to_datetime(data.Data_Evento, format="%d/%m/%Y", errors="coerce")
    data["reported_date"] = pd.to_datetime(data.Data_Registro, format="%d/%m/%Y", errors="coerce")
    humans = [c for c in data if c.startswith("DH_") and c != "DH_Descricao"]
    data["all_human_fields_zero"] = data[humans].eq(0).all(axis=1)
    data["year"] = data.event_date.dt.year
    data["month"] = data.event_date.dt.month.astype("Int64").astype(str)
    rs = data[data.Sigla_UF.eq("RS")].copy()
    if rs.Protocolo_S2iD.duplicated().any():
        raise ValueError("Protocolos repetidos no RS: conciliar versões antes de treinar.")
    pelotas = rs[rs.municipality_id.eq(PELOTAS)].copy()
    pelotas.to_csv(OUT / "eventos_pelotas.csv", index=False)
    pelotas.groupby(["year", "descricao_tipologia"]).size().rename("records").to_csv(OUT / "eventos_por_ano_tipo.csv")
    fields = pd.DataFrame({"missing": pelotas[humans].isna().sum(),
                           "declared_zero": pelotas[humans].eq(0).sum(),
                           "positive": pelotas[humans].gt(0).sum()})
    fields.to_csv(OUT / "qualidade_campos_humanos.csv")
    sector_links, sector_counts = [], []
    for _, event in pelotas.iterrows():
        codes = re.findall(r"\b\d{15}\b", str(event["Setores Censitários"]))
        if not codes:
            continue
        sector_counts.append({"protocol": event.Protocolo_S2iD,
                              "event_date": str(event.event_date.date()),
                              "declared_sector_count": len(codes),
                              "unique_sector_count": len(set(codes))})
        for code in sorted(set(codes)):
            if not code.startswith(PELOTAS):
                raise ValueError(f"Setor com prefixo de outro município: {code}")
            sector_links.append({"protocol": event.Protocolo_S2iD,
                                 "event_date": str(event.event_date.date()),
                                 "census_sector_id": code,
                                 "label_status": "declaracao_territorial_nao_validada",
                                 "affected_population_in_sector": None,
                                 "census_geometry_vintage": None})
    pd.DataFrame(sector_links).to_csv(OUT / "vinculos_evento_setor_declarados.csv", index=False)
    joined = rs.merge(territory, how="left", on="municipality_id", validate="many_to_one")
    profile = {
        "atlas_rows_brazil": len(data), "atlas_rows_rs": len(rs),
        "atlas_columns_original": original_columns,
        "national_event_min": str(data.event_date.min().date()),
        "national_event_max": str(data.event_date.max().date()),
        "pelotas_rows": len(pelotas), "pelotas_all_human_fields_zero": int(pelotas.all_human_fields_zero.sum()),
        "pelotas_duplicate_protocols": int(pelotas.Protocolo_S2iD.duplicated().sum()),
        "pelotas_invalid_dates": int(pelotas.event_date.isna().sum()),
        "pelotas_report_before_event": int((pelotas.reported_date < pelotas.event_date).sum()),
        "pelotas_census_sector_field_nonempty": int(pelotas["Setores Censitários"].notna().sum()),
        "pelotas_declared_sector_counts": sector_counts,
        "pelotas_human_missing": pelotas[humans].isna().sum().astype(int).to_dict(),
        "pelotas_types": pelotas.descricao_tipologia.value_counts().astype(int).to_dict(),
        "rs_missing_region_join": int(joined.intermediate_region.isna().sum()),
        "pelotas_water_records": int(pelotas.cobrade.isin(WATER_CODES).sum()),
        "caveat": "Registros e campos zerados não foram confirmados com FIDE original. Protocolos distintos podem pertencer ao mesmo episódio climático.",
    }
    save_json(REPORT / "auditoria.json", profile)
    return joined


def spatial_audit():
    risk = json.loads((RAW / "sgb_risco_2025.geojson").read_text())
    assert risk.get("type") == "FeatureCollection" and len(risk["features"]) > 0
    if risk.get("exceededTransferLimit"):
        raise ValueError("Consulta SGB truncada: é necessária paginação.")
    boundary = json.loads((RAW / "pelotas_limite.geojson").read_text())
    project = Transformer.from_crs("EPSG:4326", "EPSG:31982", always_xy=True).transform
    city = unary_union([transform(shape(f["geometry"]), project, interleaved=False) for f in boundary["features"]])
    records, polygons = [], []
    for feat in risk["features"]:
        props = feat["properties"]
        geom = transform(shape(feat["geometry"]), project, interleaved=False)
        if not geom.is_valid:
            raise ValueError(f"Polígono SGB inválido: {props['num_setor']}")
        polygons.append(geom)
        records.append({k: props[k] for k in ["num_setor", "local", "data_setor", "grau_risco", "num_domi", "num_pess", "tipolo_g1"]}
                       | {"area_km2": geom.area / 1e6,
                          "fraction_inside_municipality": geom.intersection(city).area / geom.area})
    sectors = pd.DataFrame(records).sort_values("num_setor")
    assert sectors.num_setor.is_unique
    sectors.to_csv(OUT / "setores_risco_sgb_2025.csv", index=False)
    union = unary_union(polygons)
    summary = {"sectors": len(sectors), "risk_counts": sectors.grau_risco.value_counts().to_dict(),
               "reported_person_estimates_sum": int(sectors.num_pess.sum()),
               "reported_dwellings_sum": int(sectors.num_domi.sum()),
               "every_person_estimate_is_four_times_dwellings": bool(sectors.num_pess.eq(4 * sectors.num_domi).all()),
               "risk_union_area_km2": union.area / 1e6,
               "risk_area_inside_municipality_km2": union.intersection(city).area / 1e6,
               "overlap_area_km2": max(0, (sum(g.area for g in polygons) - union.area) / 1e6),
               "invalid_geometries": sum(not g.is_valid for g in polygons),
               "sector_dates": sorted(sectors.data_setor.unique().tolist()),
               "caveat": "População estimada em setores de risco, sem deduplicação de moradores. Não é população observada afetada em 2024. Não entra no treinamento histórico."}
    save_json(REPORT / "territorio.json", summary)
    fig, ax = plt.subplots(figsize=(8, 8))
    def draw(geom, **kwargs):
        parts = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
        for part in parts:
            x, y = part.exterior.xy
            ax.fill(np.array(x) / 1000, np.array(y) / 1000, **kwargs)
    draw(city, facecolor="#f3f5f7", edgecolor="#64748b", linewidth=0.7)
    for feat, polygon in zip(risk["features"], polygons):
        color = "#b91c1c" if feat["properties"]["grau_risco"] == "Muito alto" else "#e99a21"
        draw(polygon, facecolor=color, edgecolor=color, alpha=0.8)
    ax.set(title="Pelotas — setores de risco de inundação, SGB 2025",
           xlabel="SIRGAS 2000 / UTM 22S — leste (km)", ylabel="Norte (km)")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color="#e99a21", label="Risco alto (6 setores)"),
                       Patch(color="#b91c1c", label="Risco muito alto (5 setores)")])
    ax.set_aspect("equal")
    fig.text(0.06, 0.015, "Fonte: SGB e limite IBGE. Mapa de risco; não representa a mancha observada de 2024.", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(REPORT / "territorio_pelotas.png", dpi=170)
    plt.close(fig)


def experiment(data):
    """Holdout temporal e Pelotas inteiramente excluída do treino.

    COBRADE é uma condição do cenário informada, nunca uma previsão do desastre.
    Contagens posteriores ao evento são apenas alvos, nunca preditores.
    """
    numeric = ["population_2010", "area_km2_2010", "density_2010"]
    eligible = data.cobrade.isin(WATER_CODES) & data.event_date.ge("2018-01-01") & data.event_date.lt("2026-01-01")
    dataset = data[eligible].copy()
    known = dataset[numeric + TARGETS].notna().all(axis=1) & dataset.intermediate_region.notna()
    excluded = dataset[~known]
    dataset = dataset[known].copy()
    assert (dataset[numeric + TARGETS] >= 0).all().all()
    dataset.to_csv(OUT / "dataset_impactos_rs.csv", index=False)
    exclusions = {"missing_features_or_targets": len(excluded), "protocols": excluded.Protocolo_S2iD.tolist()}
    ablations = {
        "rf_tipo_mes": ["cobrade", "month"],
        "rf_regiao": ["cobrade", "month", "intermediate_region"],
        "rf_regiao_territorio": ["cobrade", "month", "intermediate_region"] + numeric,
        "rf_taxa_regiao_territorio": ["cobrade", "month", "intermediate_region"] + numeric,
    }
    metrics, predictions, splits = [], [], []
    for sensitivity in ["zeros_declarados", "excluir_todos_humanos_zero"]:
        frame = dataset if sensitivity == "zeros_declarados" else dataset[~dataset.all_human_fields_zero]
        # Embargo de um mês, com limite adicional pela data declarada de registro.
        train = frame[(frame.event_date < "2022-12-01") & (frame.reported_date < "2022-12-01") & frame.municipality_id.ne(PELOTAS)]
        test = frame[frame.event_date.ge("2023-01-01")]
        if train.empty or test.empty:
            raise ValueError("Treino ou teste sem registros elegíveis.")
        assert train.event_date.max() < test.event_date.min()
        assert set(train.Protocolo_S2iD).isdisjoint(test.Protocolo_S2iD)
        assert not train.municipality_id.eq(PELOTAS).any()
        splits.append({"sensitivity": sensitivity, "train": len(train), "test": len(test),
                       "train_municipalities": train.municipality_id.nunique(),
                       "test_pelotas": int(test.municipality_id.eq(PELOTAS).sum()),
                       "train_immediate_pelotas": int(train.immediate_region.eq("430009").sum()),
                       "train_intermediate_pelotas": int(train.intermediate_region.eq("4302").sum()),
                       "train_first": str(train.event_date.min().date()),
                       "train_last": str(train.event_date.max().date()),
                       "test_first": str(test.event_date.min().date()), "test_last": str(test.event_date.max().date())})
        for target in TARGETS:
            baseline = train.groupby("cobrade")[target].median()
            outputs = {"mediana_por_tipo": test.cobrade.map(baseline).fillna(train[target].median()).to_numpy()}
            rates = train[target] / train.population_2010
            for stat in ["median", "mean"]:
                rate_by_type = rates.groupby(train.cobrade).agg(stat)
                rate = test.cobrade.map(rate_by_type).fillna(getattr(rates, stat)())
                name = "taxa_mediana_por_tipo" if stat == "median" else "taxa_media_por_tipo"
                outputs[name] = (rate * test.population_2010).to_numpy()
            for name, features in ablations.items():
                cats = [x for x in features if x not in numeric]
                nums = [x for x in features if x in numeric]
                prep = ColumnTransformer([("categories", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cats),
                                          ("numbers", "passthrough", nums)])
                model = make_pipeline(prep, RandomForestRegressor(n_estimators=200, max_depth=8,
                                            min_samples_leaf=10, random_state=42, n_jobs=2))
                fit_target = rates if name.startswith("rf_taxa_") else train[target]
                model.fit(train[features], fit_target)
                outputs[name] = np.maximum(0, model.predict(test[features]))
                if name.startswith("rf_taxa_"):
                    outputs[name] *= test.population_2010.to_numpy()
            for name, pred in outputs.items():
                for scope, mask in {
                    "RS_exceto_Pelotas": test.municipality_id.ne(PELOTAS).to_numpy(),
                    "Pelotas": test.municipality_id.eq(PELOTAS).to_numpy(),
                    "Pelotas_maio_2024": (test.municipality_id.eq(PELOTAS) & test.event_date.between("2024-05-01", "2024-05-31")).to_numpy(),
                }.items():
                    if not mask.any():
                        continue
                    actual = test.loc[mask, target].to_numpy()
                    metrics.append({"sensitivity": sensitivity, "target": target, "model": name,
                                    "scope": scope, "n": int(mask.sum()),
                                    "mae_people": float(mean_absolute_error(actual, pred[mask])),
                                    "median_ae_people": float(median_absolute_error(actual, pred[mask])),
                                    "mean_bias_people": float(np.mean(pred[mask] - actual))})
                for (_, row), value in zip(test[test.municipality_id.eq(PELOTAS)].iterrows(), pred[test.municipality_id.eq(PELOTAS)]):
                    predictions.append({"sensitivity": sensitivity, "target": target, "model": name,
                                        "protocol": row.Protocolo_S2iD, "event_date": str(row.event_date.date()),
                                        "cobrade": row.cobrade, "observed_declared": int(row[target]),
                                        "estimated_conditional": float(value)})
    pd.DataFrame(metrics).to_csv(REPORT / "metricas.csv", index=False)
    pd.DataFrame(predictions).to_csv(REPORT / "predicoes_pelotas.csv", index=False)
    save_json(REPORT / "experimento.json", {
        "task": "Estimativa condicional de impactos declarados por município/evento; retrospectiva e experimental",
        "targets": TARGETS, "excluded": exclusions, "splits": splits,
        "features": ablations, "seed": 42,
        "model": {"n_estimators": 200, "max_depth": 8, "min_samples_leaf": 10},
        "training": "2018-01-01 a 2022-11-30, registro anterior a 2022-12-01, sem Pelotas",
        "test": "2023-2025; episódios desses anos não entram no treino",
        "zero_policy": "Zero declarado preservado; sensibilidade exclui linhas com todos os danos humanos zerados. Nenhuma ausência imputada como zero.",
        "caveats": ["COBRADE e mês são condições informadas; não há previsão de ocorrência nem antecedência medida.",
                    "Censo 2010 é fixo e anterior ao treino; Censo 2022 e SGB 2025 ficam fora das features.",
                    "Snapshot do Atlas de 2026 pode conter revisões posteriores; Data_Registro não prova disponibilidade histórica do valor final.",
                    "Municípios do teste regional podem aparecer em eventos anteriores no treino; somente Pelotas tem exclusão espacial total.",
                    "Protocolos são unidades de registro, não episódios meteorológicos independentes; n não mede tamanho amostral efetivo.",
                    "Sem ajuste de hiperparâmetros no teste, sem probabilidades calibradas ou aprovação operacional."]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    for path in [RAW, OUT, REPORT]:
        path.mkdir(parents=True, exist_ok=True)
    acquire(args.download)
    territory = territories()
    data = audit_events(territory)
    spatial_audit()
    experiment(data)
    save_json(REPORT / "ambiente.json", {name: importlib.metadata.version(name) for name in
              ["pandas", "numpy", "scikit-learn", "matplotlib", "shapely", "pyproj", "requests"]})
    print(f"Auditoria, mapa, métricas e predições gravados em {REPORT}")


if __name__ == "__main__":
    main()
