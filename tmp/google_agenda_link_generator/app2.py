# -*- coding: utf-8 -*-
"""Teste simples da funcao gerar_link_google_agenda().

Execute com:

    python app2.py

Este arquivo nao usa Flask. Ele apenas chama a funcao do modulo
google_calendar_link.py e imprime os links gerados no terminal.
"""

from google_calendar_link import gerar_link_google_agenda


def imprimir_possibilidades() -> None:
    print("POSSIBILIDADES NO LINK PUBLICO")
    print("OK: location, convidados por e-mail, recorrencia RRULE, Google Meet e permissoes basicas de convidados.")
    print("NAO via link: htmlLink, created, updated, organizer, responseStatus, reminders, extendedProperties, eventType e recurringEventId.")
    print("Esses campos dependem da Google Calendar API ou so existem depois que o evento foi salvo.")
    print()


def testar_link_padrao() -> None:
    link = gerar_link_google_agenda(
        titulo="Evento_Teste2",
        data_inicio="24/08/2026",
        hora_inicio="18:30",
        data_fim="24/08/2026",
        hora_fim="23:55",
        detalhes="Teste de geracao de link sem API.",
        local="Google Meet / Sala 4B",
        timezone_local="America/Sao_Paulo",
    )

    print("LINK COM UTC CANONICO:")
    print(link)
    print()


def testar_link_com_hora_excedente() -> None:
    link = gerar_link_google_agenda(
        titulo="EventoTeste",
        data_inicio="03/06/2024",
        hora_inicio="22:30",
        data_fim="03/06/2024",
        hora_fim="23:45",
        detalhes="Teste no formato igual aos exemplos enviados.",
        local="",
        timezone_local="America/Sao_Paulo",
        usar_hora_excedente_google=True,
    )

    print("LINK COM HORA ACIMA DE 24:")
    print(link)
    print()


def testar_link_avancado() -> None:
    link = gerar_link_google_agenda(
        titulo="Evento com convidados e recorrencia",
        data_inicio="24/08/2026",
        hora_inicio="16:45",
        data_fim="24/08/2026",
        hora_fim="17:30",
        detalhes="Teste de parametros avancados via URL publica.",
        local="Supermercado Tauste",
        convidados=["convidado1@example.com", "convidado2@example.com"],
        convidados_opcionais=["opcional@example.com"],
        recorrencia="RRULE:FREQ=WEEKLY;COUNT=4",
        criar_google_meet=True,
        convidados_podem_convidar=False,
        convidados_podem_modificar=False,
        convidados_podem_ver_outros=True,
        timezone_local="America/Sao_Paulo",
    )

    print("LINK COM CONVIDADOS, RECORRENCIA, PERMISSOES E GOOGLE MEET:")
    print(link)
    print()


def testar_link_com_entrada_manual() -> None:
    print("GERADOR MANUAL")
    titulo = input("Titulo: ").strip()
    data_inicio = input("Data inicio (DD/MM/AAAA): ").strip()
    hora_inicio = input("Hora inicio (HH:MM): ").strip()
    data_fim = input("Data fim (DD/MM/AAAA): ").strip()
    hora_fim = input("Hora fim (HH:MM): ").strip()
    local = input("Local (opcional): ").strip()
    detalhes = input("Detalhes (opcional): ").strip()
    convidados = input("Convidados obrigatorios, separados por virgula (opcional): ").strip()
    convidados_opcionais = input("Convidados opcionais, separados por virgula (opcional): ").strip()
    recorrencia = input("Recorrencia RRULE, ex. RRULE:FREQ=WEEKLY;COUNT=4 (opcional): ").strip()
    criar_google_meet = input("Adicionar Google Meet? (s/N): ").strip().lower() == "s"
    convidados_podem_convidar = input("Convidados podem convidar outros? (s/N/vazio): ").strip().lower()
    convidados_podem_modificar = input("Convidados podem modificar evento? (s/N/vazio): ").strip().lower()
    convidados_podem_ver_outros = input("Convidados podem ver outros convidados? (s/N/vazio): ").strip().lower()

    usar_hora_excedente = (
        input("Usar hora acima de 24 como nos exemplos? (s/N): ")
        .strip()
        .lower()
        == "s"
    )

    link = gerar_link_google_agenda(
        titulo=titulo,
        data_inicio=data_inicio,
        hora_inicio=hora_inicio,
        data_fim=data_fim,
        hora_fim=hora_fim,
        detalhes=detalhes,
        local=local,
        convidados=convidados,
        convidados_opcionais=convidados_opcionais,
        recorrencia=recorrencia,
        criar_google_meet=criar_google_meet,
        convidados_podem_convidar=_resposta_bool_ou_none(convidados_podem_convidar),
        convidados_podem_modificar=_resposta_bool_ou_none(convidados_podem_modificar),
        convidados_podem_ver_outros=_resposta_bool_ou_none(convidados_podem_ver_outros),
        timezone_local="America/Sao_Paulo",
        usar_hora_excedente_google=usar_hora_excedente,
    )

    print()
    print("LINK GERADO:")
    print(link)


def _resposta_bool_ou_none(valor: str) -> bool | None:
    if not valor:
        return None
    return valor == "s"


if __name__ == "__main__":
    imprimir_possibilidades()
    testar_link_padrao()
    testar_link_com_hora_excedente()
    testar_link_avancado()

    resposta = input("Deseja testar com seus proprios dados? (s/N): ").strip().lower()
    if resposta == "s":
        print()
        testar_link_com_entrada_manual()
