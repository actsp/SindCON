from ..timezone import local_now


CRITICALITY_LABELS = {
    "baixa": "Baixa",
    "media": "Média",
    "alta": "Alta",
    "critica": "Crítica",
}

OPERATIONAL_ACTIONS = {
    "verde": "Monitorar",
    "laranja": "Planejar e comprar",
    "vermelho": "Agir e mitigar",
    "neutro": "Sem ação operacional",
    "sem_prazo": "Definir prazo",
}

SIGNAL_SORT_ORDER = {"vermelho": 0, "laranja": 1, "sem_prazo": 2, "verde": 3, "neutro": 4}
CRITICALITY_SORT_ORDER = {"critica": 0, "alta": 1, "media": 2, "baixa": 3}


def maintenance_due_date(order):
    """Return the explicit preventive date, with legacy date fallbacks."""
    return order.next_maintenance_date or order.scheduled_date or order.due_date


def calculate_maintenance_priority(order, today=None):
    """Calculate the operational signal without changing the workflow status."""
    today = today or local_now().date()
    due_date = maintenance_due_date(order)
    criticality = order.maintenance_criticality or "media"
    advance_days = max(int(order.alert_advance_days or 15), 0)

    if order.status in {"concluida", "cancelada"}:
        code = "neutro"
        days_remaining = None if due_date is None else (due_date - today).days
    elif due_date is None:
        code = "sem_prazo"
        days_remaining = None
    else:
        days_remaining = (due_date - today).days
        if days_remaining < 0:
            code = "vermelho"
        elif days_remaining <= advance_days:
            code = "laranja"
        else:
            code = "verde"

    return {
        "code": code,
        "label": code.replace("_", " ").title(),
        "color": {"verde": "#16803c", "laranja": "#c56a00", "vermelho": "#c62828", "neutro": "#64748b", "sem_prazo": "#64748b"}[code],
        "action": OPERATIONAL_ACTIONS[code],
        "criticality": criticality,
        "criticality_label": CRITICALITY_LABELS.get(criticality, criticality.title()),
        "days_remaining": days_remaining,
        "next_maintenance_date": due_date.isoformat() if due_date else None,
        "advance_days": advance_days,
    }


def calculate_maintenance_priorities(orders, today=None):
    return {order.id: calculate_maintenance_priority(order, today=today) for order in orders}


def operational_sort_key(order, priorities):
    signal = priorities[order.id]
    days_remaining = signal["days_remaining"]
    due_sort = days_remaining if days_remaining is not None else 999999
    return (
        SIGNAL_SORT_ORDER.get(signal["code"], 9),
        CRITICALITY_SORT_ORDER.get(signal["criticality"], 9),
        due_sort,
        order.kanban_position or 0,
        order.created_at,
    )
