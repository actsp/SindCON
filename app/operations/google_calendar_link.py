from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from zoneinfo import ZoneInfoNotFoundError


GOOGLE_CALENDAR_TEMPLATE_URL = "https://www.google.com/calendar/render"


def _normalizar_lista(valor: str | list[str] | tuple[str, ...] | None) -> list[str]:
    if not valor:
        return []
    if isinstance(valor, str):
        return [item.strip() for item in valor.split(",") if item.strip()]
    return [str(item).strip() for item in valor if str(item).strip()]


def _parse_data_hora(data: str, hora: str) -> datetime:
    return datetime.strptime(f"{data} {hora}", "%d/%m/%Y %H:%M")


def _formatar_google_utc(dt_local: datetime, timezone_local: str) -> str:
    try:
        fuso = ZoneInfo(timezone_local)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Fuso horario invalido: {timezone_local}") from exc

    dt_com_fuso = dt_local.replace(tzinfo=fuso)
    dt_utc = dt_com_fuso.astimezone(ZoneInfo("UTC"))
    return dt_utc.strftime("%Y%m%dT%H%M%SZ")


def gerar_link_google_agenda(
    titulo: str,
    data_inicio: str,
    hora_inicio: str,
    data_fim: str,
    hora_fim: str,
    detalhes: str = "",
    local: str = "",
    convidados: str | list[str] | tuple[str, ...] | None = None,
    convidados_opcionais: str | list[str] | tuple[str, ...] | None = None,
    recorrencia: str = "",
    criar_google_meet: bool = False,
    convidados_podem_convidar: bool | None = None,
    convidados_podem_modificar: bool | None = None,
    convidados_podem_ver_outros: bool | None = None,
    timezone_local: str = "America/Sao_Paulo",
    usar_hora_excedente_google: bool = False,
) -> str:
    inicio = _parse_data_hora(data_inicio, hora_inicio)
    fim = _parse_data_hora(data_fim, hora_fim)

    if fim <= inicio:
        raise ValueError("A data/hora de termino precisa ser maior que a de inicio.")

    parametros: list[tuple[str, Any]] = [
        ("action", "TEMPLATE"),
        ("text", titulo),
        ("dates", f"{_formatar_google_utc(inicio, timezone_local)}/{_formatar_google_utc(fim, timezone_local)}"),
        ("ctz", timezone_local),
    ]
    if detalhes:
        parametros.append(("details", detalhes))
    if local:
        parametros.append(("location", local))

    emails_obrigatorios = _normalizar_lista(convidados)
    emails_opcionais = [f"{email}_o" for email in _normalizar_lista(convidados_opcionais)]
    if emails_obrigatorios or emails_opcionais:
        parametros.append(("add", ",".join(emails_obrigatorios + emails_opcionais)))
    if recorrencia:
        parametros.append(("recur", recorrencia))
    if criar_google_meet:
        parametros.append(("vcon", "meet"))

    permissoes = {
        "goo.allowInvitesOther": convidados_podem_convidar,
        "goo.allowModify": convidados_podem_modificar,
        "goo.showInvitees": convidados_podem_ver_outros,
    }
    for chave, valor in permissoes.items():
        if valor is not None:
            parametros.append(("sprop", f"{chave}:{str(valor).lower()}"))

    return f"{GOOGLE_CALENDAR_TEMPLATE_URL}?{urlencode(parametros)}"
