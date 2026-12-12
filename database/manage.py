"""Migrações SQL transacionais via psql; somente biblioteca padrão do Python."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def psql(sql: str, *, transaction: bool = True) -> None:
    executable = os.environ.get("PSQL") or shutil.which("psql")
    if not executable:
        raise RuntimeError("psql não encontrado. Configure PATH ou a variável PSQL.")
    env = {**os.environ, "PGCLIENTENCODING": "UTF8"}
    subprocess.run(
        [executable, "-X", "-w", "--set=ON_ERROR_STOP=1"]
        + (["--single-transaction"] if transaction else []),
        input=sql.encode("utf-8"), env=env, check=True,
    )


def migration_script() -> str:
    sql = ["""
SET LOCAL lock_timeout = '30s';
SELECT pg_advisory_xact_lock(742901, 1);
CREATE TABLE IF NOT EXISTS public.schema_migrations (
    versao text PRIMARY KEY,
    checksum text NOT NULL,
    aplicada_em timestamptz NOT NULL DEFAULT clock_timestamp()
);
REVOKE ALL ON public.schema_migrations FROM PUBLIC;
"""]
    for file in sorted((ROOT / "migrations").glob("*.sql")):
        # Normalize line endings so Windows checkout does not change checksums.
        content = file.read_text(encoding="utf-8")
        checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
        version = file.name.replace("'", "''")
        sql.append(rf"""
DO $migration$
BEGIN
    IF EXISTS (SELECT 1 FROM public.schema_migrations
               WHERE versao = '{version}' AND checksum <> '{checksum}') THEN
        RAISE EXCEPTION 'Migração já aplicada foi alterada: {version}';
    END IF;
END $migration$;
SELECT NOT EXISTS (SELECT 1 FROM public.schema_migrations
                   WHERE versao = '{version}') AS aplicar \gset
\if :aplicar
\echo Aplicando {version}
{content}
INSERT INTO public.schema_migrations(versao, checksum)
VALUES ('{version}', '{checksum}');
\endif
""")
    return "\n".join(sql)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("migrate", "test"))
    args = parser.parse_args()
    try:
        if args.command == "migrate":
            psql(migration_script())
        else:
            files = sorted((ROOT / "tests").glob("*.sql"))
            if not files:
                raise RuntimeError("Nenhum teste SQL encontrado.")
            for file in files:
                print(f"Executando {file.name}", flush=True)
                # psql exits successfully after the explicit rollback; no fixture persists.
                psql("BEGIN;\n" + file.read_text(encoding="utf-8") + "\nROLLBACK;\n", transaction=False)
        return 0
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Falha: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
