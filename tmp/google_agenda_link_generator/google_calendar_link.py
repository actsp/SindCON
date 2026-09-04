# -*- coding: utf-8 -*-
"""Gerador de link publico para criar evento no Google Calendar.

Como usar em outro projeto:

    from google_calendar_link import gerar_link_google_agenda

    link = gerar_link_google_agenda(
        titulo="Reuniao de alinhamento",
        data_inicio="24/08/2026",
        hora_inicio="16:45",
        data_fim="24/08/2026",
        hora_fim="17:30",
        detalhes="Pauta da reuniao.",
        local="Sala 4B",
        convidados=["pessoa1@example.com", "pessoa2@example.com"],
        convidados_opcionais=["opcional@example.com"],
        recorrencia="RRULE:FREQ=WEEKLY;COUNT=4",
        criar_google_meet=True,
        convidados_podem_convidar=False,
        convidados_podem_modificar=False,
        convidados_podem_ver_outros=True,
        timezone_local="America/Sao_Paulo",
    )

    print(link)

Depois, abra o link no navegador. Se o usuario ja estiver autenticado no Google,
o Google Agenda abre a tela de criacao do evento com os campos preenchidos.

Este modulo nao usa Google Calendar API, OAuth, client_secret ou credentials.json.
Ele apenas monta a URL publica do Google Agenda no formato action=TEMPLATE.

Formatos esperados:
    - data_inicio e data_fim: DD/MM/AAAA, exemplo "24/08/2026"
    - hora_inicio e hora_fim: HH:MM, exemplo "16:45"
    - timezone_local: nome IANA, exemplo "America/Sao_Paulo"
    - recorrencia: regra RRULE, exemplo "RRULE:FREQ=WEEKLY;COUNT=4"
    - convidados: lista Python ou string separada por virgulas

Parametros de URL testaveis neste modulo:
    - text: titulo do evento
    - dates: periodo do evento
    - ctz: fuso horario
    - details: descricao
    - location: local
    - add: convidados
    - recur: recorrencia
    - vcon=meet: tentativa de criar Google Meet
    - sprop: permissoes basicas dos convidados

Limites do link publico:
    - Nao cria o evento sozinho; o usuario ainda precisa salvar no Google Agenda.
    - Nao define reminders/notificacoes nativas de forma confiavel.
    - Nao retorna htmlLink, created, updated, organizer, recurringEventId,
      extendedProperties ou eventType. Esses campos pertencem a Google Calendar API.

Dependencias:
    - Python 3.10+.
    - No Windows, instale tzdata para ZoneInfo reconhecer America/Sao_Paulo:
      pip install tzdata
"""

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
    """Converte data DD/MM/AAAA e hora HH:MM em datetime."""
    return datetime.strptime(f"{data} {hora}", "%d/%m/%Y %H:%M")


def _formatar_google_utc(dt_local: datetime, timezone_local: str) -> str:
    """Formata em UTC real no padrao YYYYMMDDTHHMMSSZ."""
    try:
        fuso = ZoneInfo(timezone_local)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Fuso horario invalido: {timezone_local}") from exc

    dt_com_fuso = dt_local.replace(tzinfo=fuso)
    dt_utc = dt_com_fuso.astimezone(ZoneInfo("UTC"))
    return dt_utc.strftime("%Y%m%dT%H%M%SZ")


def _formatar_google_com_hora_excedente(dt_local: datetime, timezone_local: str) -> str:
    """Replica links que usam horas acima de 24, como 25:30Z ou 26:55Z.

    Observacao: isso nao e o formato UTC canonico. O formato canonico deve virar
    o dia quando passa de 24h. Este modo existe apenas para compatibilidade com
    links como os exemplos enviados pelo usuario.
    """
    try:
        fuso = ZoneInfo(timezone_local)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Fuso horario invalido: {timezone_local}") from exc

    offset_segundos = dt_local.replace(tzinfo=fuso).utcoffset()
    if offset_segundos is None:
        raise ValueError(f"Fuso horario invalido: {timezone_local}")

    offset_horas = int(-offset_segundos.total_seconds() // 3600)
    hora_utc_sem_virar_dia = dt_local.hour + offset_horas
    return (
        f"{dt_local:%Y%m%d}"
        f"T{hora_utc_sem_virar_dia:02d}{dt_local.minute:02d}{dt_local.second:02d}Z"
    )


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
    """Gera link para abrir o Google Agenda com evento preenchido.

    Args:
        titulo: Titulo do evento.
        data_inicio: Data inicial no formato DD/MM/AAAA.
        hora_inicio: Hora inicial no formato HH:MM.
        data_fim: Data final no formato DD/MM/AAAA.
        hora_fim: Hora final no formato HH:MM.
        detalhes: Texto opcional da descricao.
        local: Local opcional do evento.
        convidados: E-mails dos convidados. Pode ser lista ou string separada por virgula.
        convidados_opcionais: E-mails de convidados opcionais.
        recorrencia: Regra RRULE, por exemplo RRULE:FREQ=WEEKLY;COUNT=4.
        criar_google_meet: Se True, adiciona parametro experimental vcon=meet.
        convidados_podem_convidar: Permissao de convidados chamarem outras pessoas.
        convidados_podem_modificar: Permissao de convidados editarem o evento.
        convidados_podem_ver_outros: Permissao de convidados verem a lista de convidados.
        timezone_local: Fuso IANA, por exemplo America/Sao_Paulo.
        usar_hora_excedente_google: Se True, replica exemplos com 25:30Z.
            Se False, usa UTC canonico, recomendado.

    Returns:
        URL do Google Calendar.
    """
    inicio = _parse_data_hora(data_inicio, hora_inicio)
    fim = _parse_data_hora(data_fim, hora_fim)

    if fim <= inicio:
        raise ValueError("A data/hora de termino precisa ser maior que a de inicio.")

    formatador = (
        _formatar_google_com_hora_excedente
        if usar_hora_excedente_google
        else _formatar_google_utc
    )

    parametros: list[tuple[str, Any]] = [
        ("action", "TEMPLATE"),
        ("text", titulo),
        ("dates", f"{formatador(inicio, timezone_local)}/{formatador(fim, timezone_local)}"),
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


if __name__ == "__main__":
    print("Modo igual aos exemplos, com hora excedente:")
    print(
        gerar_link_google_agenda(
            titulo="EventoTeste",
            data_inicio="03/06/2024",
            hora_inicio="22:30",
            data_fim="03/06/2024",
            hora_fim="23:45",
            usar_hora_excedente_google=True,
        )
    )

    print("\nModo UTC canonico recomendado:")
    print(
        gerar_link_google_agenda(
            titulo="Evento_Teste2",
            data_inicio="24/08/2026",
            hora_inicio="18:30",
            data_fim="24/08/2026",
            hora_fim="23:55",
        )
    )
