"""Funcoes reutilizaveis de cadastro facial e Check-In do SindCON.

Este modulo funciona como uma fachada simples para reaproveitar, em outros
projetos Flask, as funcionalidades ja existentes nos fluxos:

- /terceiros/convidados/cadastrar
- CheckIn_SindCON

As funcoes publicas principais sao:

- Cadastrar: cadastra ou atualiza um convidado/prestador facial.
- CheckIn: registra Check-In ou, se ja houver Check-In aberto, tenta Check-Out.

O modulo usa a mesma base persistente do SindCON_ERP e respeita a separacao
entre regra de negocio, persistencia e interface.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import ceil
from typing import Any, Callable, TypeVar

from flask import has_app_context

from app import create_app
from app.extensions import db
from app.models import FacialAccessLog, FacialGuest, ThirdPartyCheckIn, ThirdPartyWorker
from app.third_parties.facial_repository import (
    find_facial_guest_by_public_id,
    find_worker_for_face,
    public_facial_guest,
    upsert_facial_guest,
)
from app.timezone import local_now


TIME_PUNCH_TOLERANCE_MINUTES = 5
DEFAULT_SOURCE = "Funcoes_CheckIn"
T = TypeVar("T")


@dataclass(frozen=True)
class CheckInResult:
    ok: bool
    action: str
    message: str
    worker: dict[str, Any] | None = None
    guest: dict[str, Any] | None = None
    checkin: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "action": self.action,
            "message": self.message,
            "worker": self.worker,
            "guest": self.guest,
            "checkin": self.checkin,
        }


def Cadastrar(
    nome: str,
    email: str,
    cpf: str,
    foto_base64: str,
    *,
    consent_accepted: bool = True,
    condominium_id: int | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> dict[str, Any]:
    """Cadastra ou atualiza a foto facial de um convidado/prestador.

    Parametros minimos:
        nome: nome do visitante/prestador.
        email: e-mail usado para localizar o prestador em Terceiros.
        cpf: CPF com ou sem mascara.
        foto_base64: imagem no formato data:image/*;base64,...

    Retorno:
        dict com ok, created e guest.
    """

    def operation() -> dict[str, Any]:
        payload = {
            "nome": nome,
            "email": email,
            "cpf": cpf,
            "foto_base64": foto_base64,
            "consent_accepted": consent_accepted,
        }
        result = upsert_facial_guest(
            payload,
            condominium_id=condominium_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return {"ok": True, **result}

    return _run_with_app_context(operation)


def CheckIn(
    *,
    email: str | None = None,
    cpf: str | None = None,
    guest_id: str | None = None,
    confidence: float = 0,
    source: str = DEFAULT_SOURCE,
    permitir_checkout: bool = True,
    exigir_tolerancia_checkout: bool = True,
) -> dict[str, Any]:
    """Registra Check-In ou Check-Out de prestador.

    Use uma das formas:
        CheckIn(email="...", cpf="...")
        CheckIn(guest_id="public_id_da_base_facial", confidence=0.91)

    Regras:
        - Se nao existir Check-In aberto, cria um novo Check-In.
        - Se existir Check-In aberto e permitir_checkout=True, tenta Check-Out.
        - Se exigir_tolerancia_checkout=True, o Check-Out so ocorre perto da
          hora de saida cadastrada, com tolerancia de 5 minutos.
    """

    def operation() -> dict[str, Any]:
        guest = _find_guest(guest_id)
        worker = _find_worker(email=email, cpf=cpf, guest=guest)

        if guest_id and not guest:
            _register_facial_access(None, "not_found", confidence, source)
            return CheckInResult(
                ok=False,
                action="not_found",
                message="Convidado facial nao encontrado na base.",
            ).as_dict()

        if not worker:
            if guest:
                _register_facial_access(guest.public_id, "not_found", confidence, source)
            return CheckInResult(
                ok=False,
                action="worker_not_found",
                message="Prestador nao encontrado para os dados informados.",
                guest=_public_guest(guest),
            ).as_dict()

        if guest:
            _register_facial_access(guest.public_id, "allowed", confidence, source)

        open_checkin = _find_open_checkin(worker.id)
        if open_checkin:
            if not permitir_checkout:
                return CheckInResult(
                    ok=False,
                    action="already_open",
                    message="Ja existe Check-In aberto para este prestador.",
                    worker=_public_worker(worker),
                    guest=_public_guest(guest),
                    checkin=_public_checkin(open_checkin),
                ).as_dict()
            return _checkout(
                worker=worker,
                checkin=open_checkin,
                guest=guest,
                confidence=confidence,
                source=source,
                exigir_tolerancia=exigir_tolerancia_checkout,
            ).as_dict()

        checkin = _create_checkin(worker, confidence=confidence, source=source)
        return CheckInResult(
            ok=True,
            action="check_in",
            message="Check-In registrado.",
            worker=_public_worker(worker),
            guest=_public_guest(guest),
            checkin=_public_checkin(checkin),
        ).as_dict()

    return _run_with_app_context(operation)


def cadastrar(*args, **kwargs) -> dict[str, Any]:
    """Alias em minusculo para Cadastrar."""

    return Cadastrar(*args, **kwargs)


def checkin(*args, **kwargs) -> dict[str, Any]:
    """Alias em minusculo para CheckIn."""

    return CheckIn(*args, **kwargs)


def _run_with_app_context(operation: Callable[[], T]) -> T:
    if has_app_context():
        return operation()

    flask_app = create_app()
    with flask_app.app_context():
        return operation()


def _find_guest(guest_id: str | None) -> FacialGuest | None:
    if not str(guest_id or "").strip():
        return None
    return find_facial_guest_by_public_id(str(guest_id).strip())


def _find_worker(
    *,
    email: str | None,
    cpf: str | None,
    guest: FacialGuest | None,
) -> ThirdPartyWorker | None:
    if guest and guest.worker:
        return guest.worker

    lookup_email = email or (guest.email if guest else None)
    lookup_cpf = cpf or (guest.cpf if guest else None)
    if not lookup_email or not lookup_cpf:
        return None

    return find_worker_for_face(lookup_email, lookup_cpf)


def _find_open_checkin(worker_id: int) -> ThirdPartyCheckIn | None:
    return db.session.scalar(
        db.select(ThirdPartyCheckIn)
        .where(
            ThirdPartyCheckIn.worker_id == worker_id,
            ThirdPartyCheckIn.check_out.is_(None),
        )
        .order_by(ThirdPartyCheckIn.check_in.desc(), ThirdPartyCheckIn.id.desc())
        .limit(1)
    )


def _create_checkin(
    worker: ThirdPartyWorker,
    *,
    confidence: float = 0,
    source: str = DEFAULT_SOURCE,
) -> ThirdPartyCheckIn:
    now = local_now()
    observation = _merge_observations(
        _facial_observation("Check-in liberado", confidence) if confidence else None,
        _tolerance_observation(worker.entry_time, now),
    )
    checkin = ThirdPartyCheckIn(
        condominium_id=worker.condominium_id,
        worker_id=worker.id,
        check_in=now,
        check_out=None,
        source=str(source or DEFAULT_SOURCE)[:40],
        observation=observation,
    )
    db.session.add(checkin)
    db.session.commit()
    return checkin


def _checkout(
    *,
    worker: ThirdPartyWorker,
    checkin: ThirdPartyCheckIn,
    guest: FacialGuest | None,
    confidence: float,
    source: str,
    exigir_tolerancia: bool,
) -> CheckInResult:
    now = local_now()
    if exigir_tolerancia and not _is_within_tolerance(worker.exit_time, now):
        scheduled_label = worker.exit_time.strftime("%H:%M") if worker.exit_time else "nao cadastrada"
        return CheckInResult(
            ok=False,
            action="already_open",
            message=(
                "Check-In ja esta aberto para este prestador. "
                f"Check-Out permitido somente proximo ao horario de saida cadastrado ({scheduled_label}), "
                f"com tolerancia de {TIME_PUNCH_TOLERANCE_MINUTES} minutos."
            ),
            worker=_public_worker(worker),
            guest=_public_guest(guest),
            checkin=_public_checkin(checkin),
        )

    checkin.check_out = now
    checkin.observation = _merge_observations(
        checkin.observation,
        _facial_observation("Check-out liberado", confidence) if confidence else None,
        None if exigir_tolerancia else _tolerance_observation(worker.exit_time, now),
    )
    checkin.source = str(source or checkin.source or DEFAULT_SOURCE)[:40]
    db.session.commit()
    return CheckInResult(
        ok=True,
        action="check_out",
        message="Check-Out registrado.",
        worker=_public_worker(worker),
        guest=_public_guest(guest),
        checkin=_public_checkin(checkin),
    )


def _register_facial_access(
    public_id: str | None,
    status: str,
    confidence: float,
    source: str,
) -> None:
    guest = find_facial_guest_by_public_id(public_id) if public_id else None
    log = FacialAccessLog(
        condominium_id=guest.condominium_id if guest else None,
        facial_guest_id=guest.id if guest else None,
        status=status,
        confidence=confidence or 0,
        source=str(source or DEFAULT_SOURCE)[:60],
    )
    db.session.add(log)
    db.session.commit()


def _parse_scheduled_time(value):
    if not value:
        return None
    if hasattr(value, "hour") and hasattr(value, "minute"):
        return value
    try:
        return datetime.strptime(str(value)[:5], "%H:%M").time()
    except ValueError:
        return None


def _minutes_outside_tolerance(scheduled_time, actual_dt) -> int:
    scheduled = _parse_scheduled_time(scheduled_time)
    if not scheduled:
        return 0
    scheduled_dt = actual_dt.replace(
        hour=scheduled.hour,
        minute=scheduled.minute,
        second=0,
        microsecond=0,
    )
    difference = abs((actual_dt - scheduled_dt).total_seconds()) / 60
    return max(0, int(ceil(difference - TIME_PUNCH_TOLERANCE_MINUTES)))


def _is_within_tolerance(scheduled_time, actual_dt) -> bool:
    return _minutes_outside_tolerance(scheduled_time, actual_dt) <= 0


def _tolerance_observation(scheduled_time, actual_dt) -> str | None:
    minutes = _minutes_outside_tolerance(scheduled_time, actual_dt)
    if minutes <= 0:
        return None
    return f"Registro fora da tolerancia com erro de {minutes} minutos"


def _facial_observation(prefix: str, confidence: float) -> str:
    return f"{prefix} por reconhecimento facial. Confianca {float(confidence or 0):.2f}."


def _merge_observations(*values) -> str | None:
    observations = [str(value).strip() for value in values if str(value or "").strip()]
    return " | ".join(observations) or None


def _public_guest(guest: FacialGuest | None) -> dict[str, Any] | None:
    if not guest:
        return None
    return public_facial_guest(guest, include_photo=False)


def _public_worker(worker: ThirdPartyWorker | None) -> dict[str, Any] | None:
    if not worker:
        return None
    return {
        "id": worker.id,
        "worker_code": worker.worker_code,
        "provider_name": worker.provider_name,
        "email": worker.email,
        "cpf": worker.cpf,
        "condominium_id": worker.condominium_id,
        "entry_time": worker.entry_time.strftime("%H:%M") if worker.entry_time else None,
        "exit_time": worker.exit_time.strftime("%H:%M") if worker.exit_time else None,
        "service_type": worker.service_type,
    }


def _public_checkin(checkin: ThirdPartyCheckIn | None) -> dict[str, Any] | None:
    if not checkin:
        return None
    return {
        "id": checkin.id,
        "worker_id": checkin.worker_id,
        "check_in": checkin.check_in.isoformat(sep=" ", timespec="seconds") if checkin.check_in else None,
        "check_out": checkin.check_out.isoformat(sep=" ", timespec="seconds") if checkin.check_out else None,
        "source": checkin.source,
        "observation": checkin.observation,
    }


__all__ = [
    "Cadastrar",
    "CheckIn",
    "CheckInResult",
    "cadastrar",
    "checkin",
]
