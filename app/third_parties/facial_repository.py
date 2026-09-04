from __future__ import annotations

from uuid import uuid4

from flask import request

from ..extensions import db
from ..models import FacialAccessLog, FacialGuest, ThirdPartyWorker
from ..security import protect_text, unprotect_text
from ..timezone import local_now
from .guest_checkin import ACT_rec


CONSENT_VERSION = "LGPD-FACIAL-1.0"


def normalize_cpf(value):
    return ACT_rec.normalizar_cpf(value)


def find_worker_for_face(email, cpf, condominium_id=None):
    cpf_digits = normalize_cpf(cpf)
    query = db.select(ThirdPartyWorker).where(
        db.func.lower(ThirdPartyWorker.email) == str(email or "").strip().lower(),
        db.func.replace(
            db.func.replace(db.func.replace(db.func.replace(ThirdPartyWorker.cpf, ".", ""), "-", ""), " ", ""),
            "/",
            "",
        )
        == cpf_digits,
    )
    if condominium_id:
        query = query.where(ThirdPartyWorker.condominium_id == condominium_id)
    return db.session.scalar(query.limit(1))


def upsert_facial_guest(payload, condominium_id=None, ip_address=None, user_agent=None):
    name = ACT_rec._validar_nome(payload.get("nome") or payload.get("name") or "")
    email = ACT_rec._validar_email(payload.get("email") or "")
    cpf = normalize_cpf(payload.get("cpf") or "")
    photo = payload.get("foto_base64") or payload.get("photo") or ""
    ACT_rec._validar_foto_base64(photo)
    consent_accepted = bool(payload.get("consent_accepted") or payload.get("consentAccepted"))
    if not consent_accepted:
        raise ValueError("Aceite o termo LGPD de cadastro facial antes de salvar a foto.")

    worker = find_worker_for_face(email, cpf, condominium_id)
    condominium_id = condominium_id or (worker.condominium_id if worker else None) or 1
    guest = db.session.scalar(
        db.select(FacialGuest).where(
            FacialGuest.condominium_id == condominium_id,
            FacialGuest.cpf == cpf,
        )
    )
    created = guest is None
    if guest is None:
        guest = FacialGuest(condominium_id=condominium_id, public_id=str(uuid4()))
        db.session.add(guest)

    guest.worker_id = worker.id if worker else None
    guest.name = name
    guest.email = email
    guest.cpf = cpf
    guest.photo_protected = protect_text(photo)
    guest.consent_accepted = True
    guest.consent_version = CONSENT_VERSION
    guest.consent_ip_address = ip_address or getattr(request, "remote_addr", None)
    raw_user_agent = user_agent if user_agent is not None else getattr(request, "user_agent", "")
    guest.consent_user_agent = str(raw_user_agent or "")[:255]
    guest.active = True
    guest.deleted_at = None
    db.session.commit()
    return {"guest": public_facial_guest(guest, include_photo=True), "created": created}


def public_facial_guest(guest, include_photo=False):
    data = {
        "id": guest.public_id,
        "name": guest.name,
        "email": guest.email,
        "cpf": guest.cpf,
        "worker_id": guest.worker_id,
        "active": bool(guest.active),
        "consentAccepted": bool(guest.consent_accepted),
        "consentVersion": guest.consent_version,
        "createdAt": guest.created_at.isoformat() if guest.created_at else None,
        "updatedAt": guest.updated_at.isoformat() if guest.updated_at else None,
    }
    if include_photo:
        data["photo"] = unprotect_text(guest.photo_protected)
    return data


def list_facial_guests(include_photo=False, condominium_id=None, active_only=True):
    query = db.select(FacialGuest)
    if condominium_id:
        query = query.where(FacialGuest.condominium_id == condominium_id)
    if active_only:
        query = query.where(FacialGuest.active.is_(True), FacialGuest.deleted_at.is_(None))
    query = query.order_by(FacialGuest.name, FacialGuest.id)
    return [public_facial_guest(guest, include_photo=include_photo) for guest in db.session.scalars(query)]


def find_facial_guest_by_public_id(public_id):
    return db.session.scalar(
        db.select(FacialGuest).where(
            FacialGuest.public_id == str(public_id),
            FacialGuest.active.is_(True),
            FacialGuest.deleted_at.is_(None),
        )
    )


def find_any_facial_guest_by_public_id(public_id):
    return db.session.scalar(
        db.select(FacialGuest).where(FacialGuest.public_id == str(public_id))
    )


def register_facial_access(public_id, status, confidence=0, source="facial"):
    guest = find_facial_guest_by_public_id(public_id) if public_id else None
    log = FacialAccessLog(
        condominium_id=guest.condominium_id if guest else None,
        facial_guest_id=guest.id if guest else None,
        status=status,
        confidence=confidence or 0,
        source=source,
        ip_address=getattr(request, "remote_addr", None),
        user_agent=str(getattr(request, "user_agent", ""))[:255],
    )
    db.session.add(log)
    db.session.commit()
    return log


def delete_facial_guest(guest, hard=False):
    if hard:
        db.session.execute(
            db.update(FacialAccessLog)
            .where(FacialAccessLog.facial_guest_id == guest.id)
            .values(facial_guest_id=None)
        )
        db.session.delete(guest)
    else:
        guest.active = False
        guest.deleted_at = local_now()
        guest.photo_protected = protect_text("data:image/jpeg;base64,")
    db.session.commit()
