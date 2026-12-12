#!/usr/bin/env python3
"""
Adquire e salva em cache local a grade altimétrica REAL de Pelotas (RS)
a partir dos tiles públicos AWS Open Data Terrain Tiles (Terrarium — 100% gratuito,
sem chave de API, SRTM/Copernicus/ASTER fundido).

Fórmula Terrarium: elevation_m = (R * 256 + G + B / 256) - 32768.
"""

from __future__ import annotations

import io
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.image as mpimg
import numpy as np
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "raw" / "pelotas" / "pelotas_dem_grid.json"

LAT_MIN, LAT_MAX = -31.825, -31.635
LON_MIN, LON_MAX = -52.405, -52.125
ZOOM = 11
N_ROWS = 60
N_COLS = 80


def latlon_to_tile_xy(lat: float, lon: float, z: int) -> tuple[float, float]:
    lat_rad = math.radians(lat)
    n = 2.0**z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def fetch_terrarium_tile(z: int, x: int, y: int, session: requests.Session) -> np.ndarray:
    url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
    resp = session.get(url, timeout=20)
    resp.raise_for_status()
    img = mpimg.imread(io.BytesIO(resp.content))
    # matplotlib lê PNG 8-bit como float 0..1; converte para 0..255
    rgb = np.round(img[:, :, :3] * 255.0).astype(np.float64)
    elev = (rgb[:, :, 0] * 256.0 + rgb[:, :, 1] + rgb[:, :, 2] / 256.0) - 32768.0
    return elev


def main() -> None:
    x_min_f, y_min_f = latlon_to_tile_xy(LAT_MAX, LON_MIN, ZOOM)
    x_max_f, y_max_f = latlon_to_tile_xy(LAT_MIN, LON_MAX, ZOOM)

    tx0, tx1 = int(math.floor(x_min_f)), int(math.floor(x_max_f))
    ty0, ty1 = int(math.floor(y_min_f)), int(math.floor(y_max_f))

    session = requests.Session()
    tile_cache: dict[tuple[int, int], np.ndarray] = {}
    print(f"Baixando tiles públicos AWS Terrain (Terrarium z={ZOOM}): x={tx0}..{tx1}, y={ty0}..{ty1}")

    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            tile_cache[(tx, ty)] = fetch_terrarium_tile(ZOOM, tx, ty, session)

    lats = np.linspace(LAT_MAX, LAT_MIN, N_ROWS)
    lons = np.linspace(LON_MIN, LON_MAX, N_COLS)
    grid = np.zeros((N_ROWS, N_COLS), dtype=np.float64)

    for r, lat in enumerate(lats):
        for c, lon in enumerate(lons):
            xf, yf = latlon_to_tile_xy(float(lat), float(lon), ZOOM)
            tx, ty = int(math.floor(xf)), int(math.floor(yf))
            px = min(255, max(0, int((xf - tx) * 256)))
            py = min(255, max(0, int((yf - ty) * 256)))
            grid[r, c] = tile_cache[(tx, ty)][py, px]

    dlat = abs(float(lats[1] - lats[0]))
    dlon = abs(float(lons[1] - lons[0]))

    payload = {
        "source": "AWS Open Data Terrain Tiles (Terrarium — gratuito, sem API key)",
        "fetched_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "crs": "EPSG:4326",
        "zoom": ZOOM,
        "vertical_note": (
            "Elevação global Terrarium (EGM96/SRTM). Excelente para visualização de planícies "
            "lagunares e conectividade, mas não inclui diques finos, galerias SANEP nem datum oficial das réguas HidroSens."
        ),
        "rows": N_ROWS,
        "cols": N_COLS,
        "lat_min": LAT_MIN,
        "lat_max": LAT_MAX,
        "lon_min": LON_MIN,
        "lon_max": LON_MAX,
        "dlat": round(dlat, 6),
        "dlon": round(dlon, 6),
        "lats": [round(float(v), 5) for v in lats],
        "lons": [round(float(v), 5) for v in lons],
        "elevation_m": [[round(float(grid[r, c]), 2) for c in range(N_COLS)] for r in range(N_ROWS)],
        "stats": {
            "min_m": round(float(np.nanmin(grid)), 2),
            "p10_m": round(float(np.nanpercentile(grid, 10)), 2),
            "p25_m": round(float(np.nanpercentile(grid, 25)), 2),
            "median_m": round(float(np.nanmedian(grid)), 2),
            "p75_m": round(float(np.nanpercentile(grid, 75)), 2),
            "max_m": round(float(np.nanmax(grid)), 2),
            "water_cells_le_0_5m": int((grid <= 0.5).sum()),
            "lowland_cells_le_3m": int(((grid > 0.5) & (grid <= 3.0)).sum()),
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    print(f"OK: salvo {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")
    print("Stats:", payload["stats"])


if __name__ == "__main__":
    main()
