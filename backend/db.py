"""
Base de Conhecimento Municipal NEXO (SQLite) — Pelotas (RS).

Persiste tanto os snapshots reais auditados (abrigos de mai/2024, metadados) quanto
o ciclo operacional completo: alertas (com aprovação humana), relatos cidadãos,
missões, lotes logísticos, cadeia de rastreabilidade com hash encadeado,
mapeamento de danos e fila gratuita de notificações WhatsApp/SMS.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .channels import format_alert_messages, try_optional_webhook

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT / "data" / "nexo_municipal.db"
DASHBOARD_JSON = ROOT / "dashboard" / "data" / "pelotas_dashboard.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def compute_trace_hash(prev_hash: str, tracking_code: str, step: str, actor: str, ts: str, note: str) -> str:
    raw = f"{prev_hash}|{tracking_code}|{step}|{actor}|{ts}|{note}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


class MunicipalDB:
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.bundle = self._load_bundle()
        self._init_schema()
        self._seed_if_empty()

    def _load_bundle(self) -> dict[str, Any]:
        if not DASHBOARD_JSON.exists():
            # Compila automaticamente se ausente
            from dashboard import build_data

            build_data.main()
        with open(DASHBOARD_JSON, encoding="utf-8") as f:
            return json.load(f)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS shelters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    address TEXT NOT NULL,
                    lat REAL NOT NULL,
                    lon REAL NOT NULL,
                    may2024_families INTEGER NOT NULL,
                    may2024_people INTEGER NOT NULL,
                    capacity INTEGER NOT NULL,
                    current_occupancy INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'ativo',
                    needs_note TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phase TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    hazard_type TEXT NOT NULL,
                    target_sectors_json TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message_pop TEXT NOT NULL,
                    message_ops TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'sugerido',
                    created_by TEXT NOT NULL,
                    approved_by TEXT,
                    created_at TEXT NOT NULL,
                    issued_at TEXT
                );

                CREATE TABLE IF NOT EXISTS citizen_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_local_id TEXT UNIQUE,
                    source_profile TEXT NOT NULL,
                    reporter_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    lat REAL NOT NULL,
                    lon REAL NOT NULL,
                    sector_id TEXT,
                    description TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    photo_data_url TEXT,
                    status TEXT NOT NULL DEFAULT 'novo',
                    offline_created_at TEXT,
                    synced_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS missions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    type TEXT NOT NULL,
                    sector_id TEXT,
                    lat REAL NOT NULL,
                    lon REAL NOT NULL,
                    assigned_to TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pendente',
                    linked_report_id INTEGER,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS logistics_batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tracking_code TEXT NOT NULL UNIQUE,
                    item_type TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    unit TEXT NOT NULL,
                    origin TEXT NOT NULL,
                    destination_type TEXT NOT NULL,
                    destination_id TEXT NOT NULL,
                    destination_name TEXT NOT NULL,
                    assigned_driver TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'planejado',
                    created_at TEXT NOT NULL,
                    delivered_at TEXT
                );

                CREATE TABLE IF NOT EXISTS traceability_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL,
                    tracking_code TEXT NOT NULL,
                    step TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    lat REAL,
                    lon REAL,
                    note TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS damage_assessments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_local_id TEXT UNIQUE,
                    sector_id TEXT,
                    lat REAL NOT NULL,
                    lon REAL NOT NULL,
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    affected_units INTEGER NOT NULL,
                    estimated_loss_brl REAL NOT NULL DEFAULT 0,
                    description TEXT NOT NULL,
                    reporter TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    merged_to_history INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS notification_outbox (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id INTEGER,
                    channel TEXT NOT NULL,
                    audience TEXT NOT NULL,
                    recipient_group TEXT NOT NULL,
                    message_text TEXT NOT NULL,
                    deep_link TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pronto_gratuito',
                    created_at TEXT NOT NULL
                );
                """
            )

    def _seed_if_empty(self) -> None:
        now = utc_now()
        with self._lock, self._conn() as conn:
            # 1. 8 Abrigos oficiais de maio/2024 (dados reais do protocolo Atlas RS-F-4314407-13214-20240514)
            sh_count = conn.execute("SELECT COUNT(*) FROM shelters").fetchone()[0]
            if sh_count == 0:
                for sh in self.bundle.get("shelters_may2024", []):
                    cap = max(80, int(round(sh["people"] * 1.35 / 10.0) * 10))
                    conn.execute(
                        """
                        INSERT INTO shelters (
                            name, address, lat, lon, may2024_families, may2024_people,
                            capacity, current_occupancy, status, needs_note, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ativo', ?, ?)
                        """,
                        (
                            sh["name"],
                            sh["address"],
                            sh["lat"],
                            sh["lon"],
                            sh["families"],
                            sh["people"],
                            cap,
                            sh["people"],
                            "Referência oficial mai/2024 (Atlas/FIDE) — ocupação editável em tempo real",
                            now,
                        ),
                    )

            # 2. Alerta preventivo inicial sugerido (aguardando revisão humana)
            if conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 0:
                conn.execute(
                    """
                    INSERT INTO alerts (
                        phase, severity, hazard_type, target_sectors_json, title,
                        message_pop, message_ops, status, created_by, approved_by, created_at, issued_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'sugerido', ?, NULL, ?, NULL)
                    """,
                    (
                        "antes",
                        "alerta",
                        "compound",
                        json.dumps(["RS_PELOTAS_SR_010_SGB", "RS_PELOTAS_SR_006_SGB", "RS_PELOTAS_SR_008_SGB"]),
                        "Monitoramento Preventivo — Orla Lagunar, Laranjal e Três Vendas",
                        "Atenção preventiva para áreas baixas da Colônia Z3, Laranjal e Três Vendas diante de chuva acumulada + vento sul. Acompanhe os boletins oficiais da Defesa Civil.",
                        "Sugestão gerada pelo Motor NEXO (cenário experimental). Revisão e aprovação humana obrigatórias antes do envio WhatsApp/SMS.",
                        "Motor NEXO (Experimental)",
                        now,
                    ),
                )

            # 3. Missão operacional inicial demonstrativa (claramente marcada)
            if conn.execute("SELECT COUNT(*) FROM missions").fetchone()[0] == 0:
                conn.execute(
                    """
                    INSERT INTO missions (
                        title, type, sector_id, lat, lon, assigned_to, priority,
                        status, linked_report_id, note, created_at, updated_at
                    ) VALUES (?, 'vistoria', 'RS_PELOTAS_SR_010_SGB', -31.6993, -52.1552,
                              'Equipe Preventiva Z3 / Voluntários', 'alta', 'pendente', NULL,
                              'Vistoria preventiva do acesso único da Estrada da Colônia Z3 e nível da orla', ?, ?)
                    """,
                    ("Vistoria Preventiva — Acesso Colônia Z3", now, now),
                )

            # 4. Lote logístico inicial rastreável (cadeia de custódia)
            if conn.execute("SELECT COUNT(*) FROM logistics_batches").fetchone()[0] == 0:
                code = "NEXO-PEL-2026-001"
                cur = conn.execute(
                    """
                    INSERT INTO logistics_batches (
                        tracking_code, item_type, quantity, unit, origin,
                        destination_type, destination_id, destination_name,
                        assigned_driver, status, created_at, delivered_at
                    ) VALUES (?, 'Água Potável', 1500, 'litros', 'Hub Central Defesa Civil Pelotas',
                              'abrigo', '1', 'Z3 — Salão Paroquial João Paulo II',
                              'Entregador Voluntário 01', 'despachado', ?, NULL)
                    """,
                    (code, now),
                )
                batch_id = cur.lastrowid
                h1 = compute_trace_hash("GENESIS", code, "planejado", "Gestor Logístico", now, "Lote gerado no hub municipal")
                conn.execute(
                    """
                    INSERT INTO traceability_events (
                        batch_id, tracking_code, step, actor, lat, lon, note, timestamp, prev_hash, event_hash
                    ) VALUES (?, ?, 'planejado', 'Gestor Logístico', -31.7654, -52.3376, 'Lote gerado no hub municipal', ?, 'GENESIS', ?)
                    """,
                    (batch_id, code, now, h1),
                )
                h2 = compute_trace_hash(h1, code, "despachado", "Hub Central Defesa Civil", now, "Liberado para retirada pelo entregador")
                conn.execute(
                    """
                    INSERT INTO traceability_events (
                        batch_id, tracking_code, step, actor, lat, lon, note, timestamp, prev_hash, event_hash
                    ) VALUES (?, ?, 'despachado', 'Hub Central Defesa Civil', -31.7654, -52.3376, 'Liberado para retirada pelo entregador', ?, ?, ?)
                    """,
                    (batch_id, code, now, h1, h2),
                )

    # ---------------- QUERIES & MUTATIONS ----------------

    def list_shelters(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as conn:
            rows = conn.execute("SELECT * FROM shelters ORDER BY may2024_people DESC").fetchall()
            return [dict(r) for r in rows]

    def update_shelter(self, shelter_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now()
        with self._lock, self._conn() as conn:
            row = conn.execute("SELECT * FROM shelters WHERE id = ?", (shelter_id,)).fetchone()
            if not row:
                return None
            occ = int(data["current_occupancy"])
            cap = int(data["capacity"]) if data.get("capacity") is not None else int(row["capacity"])
            status = data.get("status") or ("lotado" if occ >= cap else row["status"])
            note = data["needs_note"] if data.get("needs_note") is not None else row["needs_note"]
            conn.execute(
                """
                UPDATE shelters
                SET current_occupancy = ?, capacity = ?, status = ?, needs_note = ?, updated_at = ?
                WHERE id = ?
                """,
                (occ, cap, status, note, now, shelter_id),
            )
            return dict(conn.execute("SELECT * FROM shelters WHERE id = ?", (shelter_id,)).fetchone())

    def list_alerts(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as conn:
            rows = conn.execute("SELECT * FROM alerts ORDER BY id DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["target_sectors"] = json.loads(d.pop("target_sectors_json") or "[]")
                out.append(d)
            return out

    def create_alert(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        with self._lock, self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO alerts (
                    phase, severity, hazard_type, target_sectors_json, title,
                    message_pop, message_ops, status, created_by, approved_by, created_at, issued_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'sugerido', ?, NULL, ?, NULL)
                """,
                (
                    payload["phase"],
                    payload["severity"],
                    payload["hazard_type"],
                    json.dumps(payload.get("target_sectors", [])),
                    payload["title"],
                    payload["message_pop"],
                    payload.get("message_ops", ""),
                    payload.get("created_by", "Operador NEXO"),
                    now,
                ),
            )
            aid = cur.lastrowid
            row = dict(conn.execute("SELECT * FROM alerts WHERE id = ?", (aid,)).fetchone())
            row["target_sectors"] = json.loads(row.pop("target_sectors_json") or "[]")
            return row

    def approve_and_dispatch_alert(
        self, alert_id: int, approved_by: str, dispatch_channels: bool = True
    ) -> dict[str, Any] | None:
        now = utc_now()
        with self._lock, self._conn() as conn:
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
            if not row:
                return None
            new_status = "emitido" if dispatch_channels else "aprovado"
            conn.execute(
                """
                UPDATE alerts
                SET status = ?, approved_by = ?, issued_at = ?
                WHERE id = ?
                """,
                (new_status, approved_by, now if dispatch_channels else None, alert_id),
            )
            alert = dict(conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone())
            alert["target_sectors"] = json.loads(alert.pop("target_sectors_json") or "[]")

            outbox_created = []
            if dispatch_channels:
                msgs = format_alert_messages(alert)
                for m in msgs:
                    delivery_status = try_optional_webhook({"alert_id": alert_id, **m})
                    cur = conn.execute(
                        """
                        INSERT INTO notification_outbox (
                            alert_id, channel, audience, recipient_group,
                            message_text, deep_link, status, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            alert_id,
                            m["channel"],
                            m["audience"],
                            m["recipient_group"],
                            m["message_text"],
                            m["deep_link"],
                            delivery_status,
                            now,
                        ),
                    )
                    outbox_created.append(
                        dict(conn.execute("SELECT * FROM notification_outbox WHERE id = ?", (cur.lastrowid,)).fetchone())
                    )
            alert["outbox_generated"] = outbox_created
            return alert

    def list_outbox(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as conn:
            rows = conn.execute("SELECT * FROM notification_outbox ORDER BY id DESC LIMIT 40").fetchall()
            return [dict(r) for r in rows]

    def list_reports(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as conn:
            rows = conn.execute("SELECT * FROM citizen_reports ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def create_report(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        cid = payload.get("client_local_id")
        with self._lock, self._conn() as conn:
            if cid:
                existing = conn.execute(
                    "SELECT * FROM citizen_reports WHERE client_local_id = ?", (cid,)
                ).fetchone()
                if existing:
                    return dict(existing)
            cur = conn.execute(
                """
                INSERT INTO citizen_reports (
                    client_local_id, source_profile, reporter_name, category,
                    lat, lon, sector_id, description, severity, photo_data_url,
                    status, offline_created_at, synced_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'novo', ?, ?)
                """,
                (
                    cid,
                    payload.get("source_profile", "populacao"),
                    payload.get("reporter_name", "Morador(a) Pelotas"),
                    payload["category"],
                    float(payload["lat"]),
                    float(payload["lon"]),
                    payload.get("sector_id"),
                    payload["description"],
                    payload.get("severity", "alta"),
                    payload.get("photo_data_url"),
                    payload.get("offline_created_at"),
                    now,
                ),
            )
            return dict(conn.execute("SELECT * FROM citizen_reports WHERE id = ?", (cur.lastrowid,)).fetchone())

    def update_report(
        self, report_id: int, status: str, create_mission: bool = False, assigned_to: str = "Equipe Defesa Civil"
    ) -> dict[str, Any] | None:
        now = utc_now()
        with self._lock, self._conn() as conn:
            row = conn.execute("SELECT * FROM citizen_reports WHERE id = ?", (report_id,)).fetchone()
            if not row:
                return None
            conn.execute("UPDATE citizen_reports SET status = ? WHERE id = ?", (status, report_id))
            updated = dict(conn.execute("SELECT * FROM citizen_reports WHERE id = ?", (report_id,)).fetchone())

            if create_mission:
                cat_map = {
                    "pessoa_ilhada": "resgate",
                    "via_bloqueada": "desobstrucao",
                    "alagamento": "vistoria",
                    "falta_agua": "apoio_social",
                    "dano_imovel": "vistoria",
                }
                m_type = cat_map.get(updated["category"], "vistoria")
                cur = conn.execute(
                    """
                    INSERT INTO missions (
                        title, type, sector_id, lat, lon, assigned_to, priority,
                        status, linked_report_id, note, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pendente', ?, ?, ?, ?)
                    """,
                    (
                        f"Atender relato #{report_id} ({updated['category']})",
                        m_type,
                        updated["sector_id"],
                        updated["lat"],
                        updated["lon"],
                        assigned_to,
                        updated["severity"],
                        report_id,
                        updated["description"],
                        now,
                        now,
                    ),
                )
                updated["created_mission"] = dict(
                    conn.execute("SELECT * FROM missions WHERE id = ?", (cur.lastrowid,)).fetchone()
                )
            return updated

    def list_missions(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as conn:
            rows = conn.execute("SELECT * FROM missions ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def create_mission(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        with self._lock, self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO missions (
                    title, type, sector_id, lat, lon, assigned_to, priority,
                    status, linked_report_id, note, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pendente', ?, '', ?, ?)
                """,
                (
                    payload["title"],
                    payload["type"],
                    payload.get("sector_id"),
                    float(payload.get("lat", -31.765)),
                    float(payload.get("lon", -52.33)),
                    payload.get("assigned_to", "Voluntários / Defesa Civil"),
                    payload.get("priority", "alta"),
                    payload.get("linked_report_id"),
                    now,
                    now,
                ),
            )
            return dict(conn.execute("SELECT * FROM missions WHERE id = ?", (cur.lastrowid,)).fetchone())

    def update_mission(self, mission_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now()
        with self._lock, self._conn() as conn:
            row = conn.execute("SELECT * FROM missions WHERE id = ?", (mission_id,)).fetchone()
            if not row:
                return None
            assigned = payload.get("assigned_to") or row["assigned_to"]
            note = payload["note"] if payload.get("note") is not None else row["note"]
            conn.execute(
                "UPDATE missions SET status = ?, assigned_to = ?, note = ?, updated_at = ? WHERE id = ?",
                (payload["status"], assigned, note, now, mission_id),
            )
            return dict(conn.execute("SELECT * FROM missions WHERE id = ?", (mission_id,)).fetchone())

    def list_batches(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as conn:
            rows = conn.execute("SELECT * FROM logistics_batches ORDER BY id DESC").fetchall()
            out = []
            for r in rows:
                b = dict(r)
                events = conn.execute(
                    "SELECT * FROM traceability_events WHERE batch_id = ? ORDER BY id ASC", (b["id"],)
                ).fetchall()
                b["trace"] = [dict(e) for e in events]
                out.append(b)
            return out

    def create_batch(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        with self._lock, self._conn() as conn:
            next_num = conn.execute("SELECT COUNT(*) FROM logistics_batches").fetchone()[0] + 1
            code = f"NEXO-PEL-2026-{next_num:03d}"
            cur = conn.execute(
                """
                INSERT INTO logistics_batches (
                    tracking_code, item_type, quantity, unit, origin,
                    destination_type, destination_id, destination_name,
                    assigned_driver, status, created_at, delivered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'planejado', ?, NULL)
                """,
                (
                    code,
                    payload["item_type"],
                    int(payload["quantity"]),
                    payload.get("unit", "unidades"),
                    payload.get("origin", "Hub Central Defesa Civil Pelotas"),
                    payload.get("destination_type", "abrigo"),
                    str(payload.get("destination_id", "")),
                    payload["destination_name"],
                    payload.get("assigned_driver", "Entregador Voluntário"),
                    now,
                ),
            )
            bid = cur.lastrowid
            actor = payload.get("actor", "Gestor Logístico")
            ev_hash = compute_trace_hash("GENESIS", code, "planejado", actor, now, "Lote registrado")
            conn.execute(
                """
                INSERT INTO traceability_events (
                    batch_id, tracking_code, step, actor, lat, lon, note, timestamp, prev_hash, event_hash
                ) VALUES (?, ?, 'planejado', ?, -31.7654, -52.3376, 'Lote registrado', ?, 'GENESIS', ?)
                """,
                (bid, code, actor, now, ev_hash),
            )
        return self.get_batch_by_code(code)  # type: ignore[return-value]

    def advance_batch(self, batch_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now()
        code: str | None = None
        with self._lock, self._conn() as conn:
            row = conn.execute("SELECT * FROM logistics_batches WHERE id = ?", (batch_id,)).fetchone()
            if not row:
                return None
            code = row["tracking_code"]
            new_status = payload["status"]
            delivered_at = now if new_status == "entregue" else row["delivered_at"]
            conn.execute(
                "UPDATE logistics_batches SET status = ?, delivered_at = ? WHERE id = ?",
                (new_status, delivered_at, batch_id),
            )
            last_ev = conn.execute(
                "SELECT event_hash FROM traceability_events WHERE batch_id = ? ORDER BY id DESC LIMIT 1",
                (batch_id,),
            ).fetchone()
            prev_hash = last_ev["event_hash"] if last_ev else "GENESIS"
            actor = payload.get("actor", "Entregador")
            note = payload.get("note", "") or f"Status atualizado para {new_status}"
            ev_hash = compute_trace_hash(prev_hash, code, new_status, actor, now, note)
            conn.execute(
                """
                INSERT INTO traceability_events (
                    batch_id, tracking_code, step, actor, lat, lon, note, timestamp, prev_hash, event_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (batch_id, code, new_status, actor, payload.get("lat"), payload.get("lon"), note, now, prev_hash, ev_hash),
            )
        return self.get_batch_by_code(code)

    def get_batch_by_code(self, tracking_code: str) -> dict[str, Any] | None:
        with self._lock, self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM logistics_batches WHERE UPPER(tracking_code) = UPPER(?)",
                (tracking_code.strip(),),
            ).fetchone()
            if not row:
                return None
            b = dict(row)
            events = conn.execute(
                "SELECT * FROM traceability_events WHERE batch_id = ? ORDER BY id ASC", (b["id"],)
            ).fetchall()
            b["trace"] = [dict(e) for e in events]
            # Verifica integridade da cadeia de hashes
            chain_ok = True
            prev = "GENESIS"
            for ev in b["trace"]:
                expected = compute_trace_hash(
                    prev, ev["tracking_code"], ev["step"], ev["actor"], ev["timestamp"], ev["note"]
                )
                if ev["prev_hash"] != prev or ev["event_hash"] != expected:
                    chain_ok = False
                prev = ev["event_hash"]
            b["chain_verified"] = chain_ok
            return b

    def list_damages(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as conn:
            rows = conn.execute("SELECT * FROM damage_assessments ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def create_damage(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        cid = payload.get("client_local_id")
        with self._lock, self._conn() as conn:
            if cid:
                existing = conn.execute(
                    "SELECT * FROM damage_assessments WHERE client_local_id = ?", (cid,)
                ).fetchone()
                if existing:
                    return dict(existing)
            cur = conn.execute(
                """
                INSERT INTO damage_assessments (
                    client_local_id, sector_id, lat, lon, category, severity,
                    affected_units, estimated_loss_brl, description, reporter,
                    created_at, merged_to_history
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    cid,
                    payload.get("sector_id"),
                    float(payload.get("lat", -31.765)),
                    float(payload.get("lon", -52.33)),
                    payload["category"],
                    payload["severity"],
                    int(payload.get("affected_units", 1)),
                    float(payload.get("estimated_loss_brl", 0.0)),
                    payload["description"],
                    payload.get("reporter", "Vistoria de Campo"),
                    now,
                ),
            )
            return dict(conn.execute("SELECT * FROM damage_assessments WHERE id = ?", (cur.lastrowid,)).fetchone())

    def consolidate_historical_learning(self) -> dict[str, Any]:
        """
        Consolida relatos verificados e danos pós-evento como registros de aprendizado
        em camada própria (NUNCA sobrescreve o snapshot oficial do Atlas 1991–2025).
        """
        with self._lock, self._conn() as conn:
            conn.execute("UPDATE damage_assessments SET merged_to_history = 1 WHERE merged_to_history = 0")
            damages = [dict(r) for r in conn.execute("SELECT * FROM damage_assessments").fetchall()]
            verified_reports = conn.execute(
                "SELECT COUNT(*) FROM citizen_reports WHERE status IN ('verificado', 'resolvido')"
            ).fetchone()[0]
            total_loss = sum(float(d["estimated_loss_brl"]) for d in damages)
            total_units = sum(int(d["affected_units"]) for d in damages)
            by_cat: dict[str, int] = {}
            for d in damages:
                by_cat[d["category"]] = by_cat.get(d["category"], 0) + int(d["affected_units"])

        return {
            "consolidated_at": utc_now(),
            "atlas_official_events_preserved": len(self.bundle.get("events", [])),
            "field_damage_records": len(damages),
            "field_affected_units_sum": total_units,
            "field_estimated_loss_brl": round(total_loss, 2),
            "verified_citizen_reports": verified_reports,
            "units_by_category": by_cat,
            "recalibration_ready": len(damages) > 0 or verified_reports > 0,
            "note": "Registros operacionais consolidados em camada separada para futura calibração; o snapshot oficial do Atlas permanece imutável.",
        }
