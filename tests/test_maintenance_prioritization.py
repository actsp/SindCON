from datetime import date
from types import SimpleNamespace

from app.maintenance.prioritization import calculate_maintenance_priority


def make_order(status="aberta", due_date=None, advance_days=15, criticality="media"):
    return SimpleNamespace(
        status=status,
        next_maintenance_date=due_date,
        scheduled_date=None,
        due_date=None,
        alert_advance_days=advance_days,
        maintenance_criticality=criticality,
    )


def test_maintenance_priority_is_green_outside_alert_window():
    result = calculate_maintenance_priority(
        make_order(due_date=date(2026, 12, 31)),
        today=date(2026, 11, 28),
    )
    assert result["code"] == "verde"
    assert result["action"] == "Monitorar"
    assert result["days_remaining"] == 33


def test_maintenance_priority_is_orange_inside_dynamic_window():
    result = calculate_maintenance_priority(
        make_order(due_date=date(2026, 12, 5), advance_days=7, criticality="alta"),
        today=date(2026, 11, 28),
    )
    assert result["code"] == "laranja"
    assert result["action"] == "Planejar e comprar"
    assert result["advance_days"] == 7


def test_maintenance_priority_is_red_after_due_date():
    result = calculate_maintenance_priority(
        make_order(due_date=date(2026, 11, 27), criticality="critica"),
        today=date(2026, 11, 28),
    )
    assert result["code"] == "vermelho"
    assert result["action"] == "Agir e mitigar"
