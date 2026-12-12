"""
Canais gratuitos de comunicação de alertas e logística: WhatsApp e SMS (sem API paga).

- Gera links nativos clicáveis `https://wa.me/?text=...` e `sms:?body=...`
- Mantém registro auditável na fila `notification_outbox` do SQLite
- Aceita opcionalmente `NEXO_WEBHOOK_URL` para integração com gateways open-source
"""

from __future__ import annotations

import os
import urllib.parse
from typing import Any

import requests


def build_whatsapp_link(text: str, phone: str = "") -> str:
    encoded = urllib.parse.quote(text, safe="")
    clean_phone = "".join(ch for ch in phone if ch.isdigit())
    if clean_phone:
        return f"https://wa.me/{clean_phone}?text={encoded}"
    return f"https://wa.me/?text={encoded}"


def build_sms_link(text: str, phone: str = "") -> str:
    # SMS compacto (até ~300 chars) para compatibilidade ampla
    compact = text.strip()
    if len(compact) > 300:
        compact = compact[:297].rstrip() + "..."
    encoded = urllib.parse.quote(compact, safe="")
    clean_phone = "".join(ch for ch in phone if ch.isdigit() or ch == "+")
    return f"sms:{clean_phone}?body={encoded}"


def format_alert_messages(alert: dict[str, Any]) -> list[dict[str, str]]:
    sev = str(alert.get("severity", "alerta")).upper()
    title = str(alert.get("title", "Alerta NEXO Pelotas"))
    msg_pop = str(alert.get("message_pop", "")).strip()
    msg_ops = str(alert.get("message_ops", "")).strip() or msg_pop

    wa_pop = (
        f"🚨 *NEXO PELOTAS — {sev}*\n"
        f"*{title}*\n\n"
        f"{msg_pop}\n\n"
        f"📍 Acompanhe abrigos e envie relatos (funciona offline): /mobile/\n"
        f"🏛️ Validação: {alert.get('approved_by') or 'Defesa Civil Pelotas'}"
    )
    sms_pop = f"NEXO PELOTAS [{sev}]: {msg_pop}"
    wa_ops = (
        f"🛡️ *NEXO OPERAÇÕES — {sev}*\n"
        f"*{title}*\n"
        f"{msg_ops}\n"
        f"Status: {alert.get('status', 'emitido')}"
    )

    return [
        {
            "channel": "whatsapp",
            "audience": "populacao",
            "recipient_group": "Grupos Comunitários / Bairros Prioritários (Pelotas)",
            "message_text": wa_pop,
            "deep_link": build_whatsapp_link(wa_pop),
        },
        {
            "channel": "sms",
            "audience": "populacao",
            "recipient_group": "Lista Defesa Civil SMS (Áreas de Risco SGB)",
            "message_text": sms_pop[:300],
            "deep_link": build_sms_link(sms_pop),
        },
        {
            "channel": "whatsapp",
            "audience": "equipes_voluntarios",
            "recipient_group": "Equipes Defesa Civil, Voluntários e Entregadores",
            "message_text": wa_ops,
            "deep_link": build_whatsapp_link(wa_ops),
        },
    ]


def try_optional_webhook(payload: dict[str, Any]) -> str:
    """Envia para webhook open-source apenas se NEXO_WEBHOOK_URL estiver configurado."""
    url = os.environ.get("NEXO_WEBHOOK_URL", "").strip()
    if not url:
        return "pronto_gratuito"
    try:
        resp = requests.post(url, json=payload, timeout=4)
        return "webhook_enviado" if resp.ok else f"webhook_erro_{resp.status_code}"
    except Exception:
        return "webhook_indisponivel_fallback_local"
