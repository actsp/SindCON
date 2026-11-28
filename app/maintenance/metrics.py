from decimal import Decimal

from .prioritization import calculate_maintenance_priorities


def maintenance_metrics(orders):
    priorities = calculate_maintenance_priorities(orders)
    active = [order for order in orders if order.status not in {"concluida", "cancelada"}]
    completed = [order for order in orders if order.status == "concluida"]
    planned_cost = sum((Decimal(order.estimated_cost or 0) for order in orders), Decimal("0"))
    actual_cost = sum((Decimal(order.actual_cost or 0) for order in orders), Decimal("0"))
    overdue = [order for order in active if priorities[order.id]["code"] == "vermelho"]
    orange = [order for order in active if priorities[order.id]["code"] == "laranja"]
    evidence_pending = [order for order in active if not order.evidences]
    return {
        "total": len(orders),
        "active": len(active),
        "completed": len(completed),
        "completion_rate": round((len(completed) / len(orders)) * 100, 1) if orders else 0,
        "overdue": len(overdue),
        "orange": len(orange),
        "evidence_pending": len(evidence_pending),
        "planned_cost": planned_cost,
        "actual_cost": actual_cost,
        "cost_variance": actual_cost - planned_cost,
        "priorities": priorities,
    }
