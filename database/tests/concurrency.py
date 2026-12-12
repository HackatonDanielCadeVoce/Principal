"""Teste real em duas conexões, em banco temporário criado e removido pelo script."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
PSQL = os.environ.get("PSQL") or shutil.which("psql")
ENV = {**os.environ, "PGCLIENTENCODING": "UTF8"}


def run(sql, env, *, check=True):
    result = subprocess.run(
        [PSQL, "-X", "-w", "-v", "ON_ERROR_STOP=1", "-Atq"],
        input=sql, encoding="utf-8", env=env, capture_output=True, timeout=40,
    )
    if check and result.returncode:
        raise RuntimeError(result.stderr)
    return result


def main():
    if not PSQL:
        raise RuntimeError("psql não encontrado")
    name = "dc_test_" + uuid.uuid4().hex
    env = {**ENV, "PGDATABASE": name}
    created = False
    try:
        run(f'CREATE DATABASE "{name}";', ENV)
        created = True
        migration = subprocess.run(
            [sys.executable, str(ROOT / "manage.py"), "migrate"],
            env=env, capture_output=True, encoding="utf-8", timeout=60,
        )
        if migration.returncode:
            raise RuntimeError(migration.stderr)
        run("""
        INSERT INTO dc.local(municipio,uf,referencia,origem)
          VALUES('Pelotas','RS','Teste concorrente','teste');
        INSERT INTO dc.orgao(nome,tipo) VALUES('Teste','municipal');
        INSERT INTO dc.usuario_interno(orgao_id,identificador_autenticacao,nome_exibicao)
          SELECT id,'teste','Teste' FROM dc.orgao;
        INSERT INTO dc.deposito(nome,local_id,orgao_id)
          SELECT 'Teste',l.id,o.id FROM dc.local l CROSS JOIN dc.orgao o;
        INSERT INTO dc.material(codigo,nome,unidade,fracionavel) VALUES('TESTE','Teste','un',false);
        BEGIN;
        WITH m AS (
          INSERT INTO dc.movimentacao_estoque(tipo,destino_deposito_id,responsavel_id,efetivada_em,motivo)
          SELECT 'entrada',d.id,u.id,now(),'Estoque inicial' FROM dc.deposito d CROSS JOIN dc.usuario_interno u
          RETURNING id)
        INSERT INTO dc.item_movimentacao(movimentacao_id,material_id,quantidade)
          SELECT m.id,i.id,10 FROM m CROSS JOIN dc.material i;
        COMMIT;
        """, env)
        withdrawal = """
        WITH m AS (
          INSERT INTO dc.movimentacao_estoque(tipo,origem_deposito_id,responsavel_id,efetivada_em,motivo)
          SELECT 'saida',d.id,u.id,now(),'Teste concorrente' FROM dc.deposito d CROSS JOIN dc.usuario_interno u
          RETURNING id)
        INSERT INTO dc.item_movimentacao(movimentacao_id,material_id,quantidade)
          SELECT m.id,i.id,7 FROM m CROSS JOIN dc.material i;
        """
        # Wait for the first session to own the lock, then submit the second write.
        first = subprocess.Popen(
            [PSQL, "-X", "-w", "-v", "ON_ERROR_STOP=1", "-Atq"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            encoding="utf-8", env=env,
        )
        first.stdin.write("BEGIN;\n" + withdrawal + "\n\\echo LOCKED\nSELECT pg_sleep(1);\nCOMMIT;\n")
        first.stdin.close()
        marker = first.stdout.readline().strip()
        if marker != "LOCKED":
            raise RuntimeError("Primeira sessão não adquiriu lock: " + first.stderr.read())
        second = run("BEGIN;\n" + withdrawal + "\nCOMMIT;", env, check=False)
        first.wait(timeout=20)
        if first.returncode or second.returncode == 0 or "Saldo de estoque insuficiente" not in second.stderr:
            raise AssertionError("Saídas concorrentes não foram serializadas corretamente")
        balance = run("SELECT saldo FROM dc.saldo_estoque;", env).stdout.strip()
        if balance != "3.000":
            raise AssertionError(f"Saldo esperado 3, recebido {balance}")
        print("OK: duas saídas de 7 com saldo 10; apenas uma confirmada, saldo 3.")

        duplicate = "INSERT INTO dc.pessoa(nome,cpf) VALUES('Teste concorrente','12345678901');"
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: run(duplicate, env, check=False), range(2)))
        if sorted(r.returncode == 0 for r in results) != [False, True]:
            raise AssertionError("CPF concorrente não respeitou unicidade")
        print("OK: CPF concorrente cria apenas uma pessoa.")
        replay = subprocess.run(
            [sys.executable, str(ROOT / "manage.py"), "migrate"],
            env=env, capture_output=True, encoding="utf-8", timeout=60,
        )
        if replay.returncode or "Aplicando" in replay.stdout:
            raise AssertionError("Reexecução das migrações não foi idempotente")
        print("OK: migrações reaplicadas sem recriar tabelas ou catálogos.")
        run("UPDATE public.schema_migrations SET checksum='alterado' WHERE versao='001_estrutura.sql';", env)
        tampered = subprocess.run(
            [sys.executable, str(ROOT / "manage.py"), "migrate"],
            env=env, capture_output=True, encoding="utf-8", timeout=60,
        )
        if tampered.returncode == 0 or "001_estrutura.sql" not in tampered.stderr:
            raise AssertionError("Checksum divergente não interrompeu a migração")
        print("OK: checksum divergente bloqueia reexecução.")
    finally:
        if created:
            # The identifier is generated locally, never taken from user input.
            run(f'DROP DATABASE "{name}" WITH (FORCE);', ENV)


if __name__ == "__main__":
    main()
