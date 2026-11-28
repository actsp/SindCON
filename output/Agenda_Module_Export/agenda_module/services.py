from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

from .google_calendar_link import gerar_link_google_agenda


MONTH_NAMES_PT = [
    "",
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
]
WEEKDAY_SHORT_PT = ["SEG", "TER", "QUA", "QUI", "SEX", "SAB", "DOM"]


def parse_month(value: str | None) -> date:
    raw_value = value or date.today().strftime("%Y-%m")
    try:
        return datetime.strptime(raw_value, "%Y-%m").date().replace(day=1)
    except ValueError:
        return date.today().replace(day=1)


def month_bounds(month_date: date) -> tuple[datetime, datetime, date]:
    month_start = datetime.combine(month_date, datetime.min.time())
    next_month = (month_date.replace(day=28) + timedelta(days=4)).replace(day=1)
    month_end = datetime.combine(next_month, datetime.min.time())
    return month_start, month_end, next_month


def previous_month(month_date: date) -> date:
    return (month_date - timedelta(days=1)).replace(day=1)


def agenda_month_grid(month_date: date, rows) -> list[list[dict]]:
    calendar.setfirstweekday(calendar.MONDAY)
    event_dates = {event.start_at.date() for event in rows}
    today = date.today()
    weeks = []
    for week in calendar.monthcalendar(month_date.year, month_date.month):
        days = []
        for day_number in week:
            current = date(month_date.year, month_date.month, day_number) if day_number else None
            days.append(
                {
                    "date": current,
                    "number": current.day if current else "",
                    "is_today": current == today if current else False,
                    "has_events": current in event_dates if current else False,
                }
            )
        weeks.append(days)
    return weeks


def calendar_event_google_link(event) -> str:
    end_at = event.end_at or (event.start_at + timedelta(hours=1))
    return gerar_link_google_agenda(
        titulo=event.title,
        data_inicio=event.start_at.strftime("%d/%m/%Y"),
        hora_inicio=event.start_at.strftime("%H:%M"),
        data_fim=end_at.strftime("%d/%m/%Y"),
        hora_fim=end_at.strftime("%H:%M"),
        detalhes=event.description or "",
        local=event.location or "",
        timezone_local="America/Sao_Paulo",
    )


def group_events_by_date(rows) -> dict:
    grouped = {}
    for event in rows:
        grouped.setdefault(event.start_at.date(), []).append(event)
    return grouped
