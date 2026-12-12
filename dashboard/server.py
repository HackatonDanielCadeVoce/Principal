#!/usr/bin/env python3
"""
Ponto de entrada unificado do Ecossistema NEXO (FastAPI + Uvicorn).
Uso:
  python3 dashboard/server.py
  python3 dashboard/server.py --port 8050 --rebuild
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DASH_DIR = ROOT / "dashboard"
DATA_FILE = DASH_DIR / "data" / "pelotas_dashboard.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor FastAPI + Uvicorn do Ecossistema NEXO Pelotas")
    parser.add_argument("--host", default="127.0.0.1", help="Endereço de bind (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8050, help="Porta HTTP (padrão: 8050)")
    parser.add_argument("--rebuild", action="store_true", help="Recompila o JSON a partir dos dados locais")
    args = parser.parse_args()

    if args.rebuild or not DATA_FILE.exists():
        print("Compilando dados reais de Pelotas...")
        subprocess.run([sys.executable, str(DASH_DIR / "build_data.py")], check=True)

    import uvicorn

    print(f"Sistema Web NEXO:     http://{args.host}:{args.port}/")
    print(f"Interface Mobile PWA: http://{args.host}:{args.port}/mobile/")
    print(f"API OpenAPI Docs:     http://{args.host}:{args.port}/docs")
    uvicorn.run("backend.api:app", host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
