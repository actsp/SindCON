from __future__ import annotations

from typing import Any

from flask import current_app
from ...extensions import db
from ...models import FacialAccessLog, FacialGuest

from . import ACT_rec
from .adapters import GuestCheckinJsonAdapter, guest_checkin_adapter
from ..facial_repository import (
    list_facial_guests,
    register_facial_access,
    upsert_facial_guest,
)


def _admin_password():
    return current_app.config.get("GUEST_CHECKIN_ADMIN_PASSWORD", "admin123")


def _auth_token():
    return current_app.config.get("GUEST_CHECKIN_AUTH_TOKEN", "local-dev-token")


class GuestCheckinService:
    """Business boundary for guest self-registration and gate access."""

    def __init__(self, adapter: GuestCheckinJsonAdapter | None = None):
        self.adapter = adapter or guest_checkin_adapter()

    def cadastrar_convidado(self, payload: dict[str, Any]):
        return upsert_facial_guest(payload)

    def login_portaria(self, senha: str):
        return ACT_rec.login_portaria(
            senha=senha,
            admin_password=_admin_password(),
            auth_token=_auth_token(),
        )

    def carregar_portaria(self, token: str):
        ACT_rec._exigir_token(token, _auth_token())
        return {"guests": list_facial_guests(include_photo=True), "accessLogs": [], "guestCount": len(list_facial_guests()), "logCount": 0}

    def listar_convidados(self, token: str):
        ACT_rec._exigir_token(token, _auth_token())
        return list_facial_guests(include_photo=True)

    def registrar_acesso(self, token: str, payload: dict[str, Any]):
        ACT_rec._exigir_token(token, _auth_token())
        log = register_facial_access(
            payload.get("guest_id") or payload.get("guestId"),
            payload.get("status") or "not_found",
            payload.get("confidence") or 0,
            source="portaria",
        )
        return {"log": {"id": log.id, "status": log.status, "confidence": float(log.confidence or 0), "createdAt": log.created_at.isoformat()}}

    def resetar_bases(self, token: str):
        ACT_rec._exigir_token(token, _auth_token())
        db.session.query(FacialAccessLog).delete()
        db.session.query(FacialGuest).delete()
        db.session.commit()
        return {"ok": True, "message": "Base facial persistente foi resetada."}

    def comparar_descritores(self, payload: dict[str, Any]):
        return ACT_rec.comparar_descritores_faciais(
            descritor_atual=payload.get("descritor_atual") or payload.get("descriptor") or [],
            descritores_cadastrados=payload.get("descritores_cadastrados") or payload.get("registeredDescriptors") or [],
            threshold=float(payload.get("threshold", 0.48)),
        )


def guest_checkin_service():
    return GuestCheckinService()
