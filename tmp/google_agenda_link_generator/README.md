# Google Agenda Link Generator

Gerador simples de link publico para criar evento no Google Agenda.

Este pacote nao usa Flask, Google Calendar API, OAuth, `credentials.json` ou `token.json`.
Ele apenas monta a URL do Google Calendar no formato `action=TEMPLATE`.

## Arquivos

- `google_calendar_link.py`: modulo com a funcao `gerar_link_google_agenda()`.
- `app2.py`: programa de teste pelo terminal.
- `requirements.txt`: dependencia `tzdata` para fuso horario no Windows.

## Executar Teste

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app2.py
```

## Usar Em Outro Projeto

Copie `google_calendar_link.py` para seu projeto e importe:

```python
from google_calendar_link import gerar_link_google_agenda

link = gerar_link_google_agenda(
    titulo="EventoTeste",
    data_inicio="24/08/2026",
    hora_inicio="16:45",
    data_fim="24/08/2026",
    hora_fim="17:30",
    detalhes="Teste de agendamento via URL.",
    local="Supermercado Tauste",
    timezone_local="America/Sao_Paulo",
)

print(link)
```

Abra o link gerado no navegador. Se o usuario estiver autenticado no Google, o Google Agenda abrira a tela de criacao do evento preenchida.
