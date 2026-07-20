from sqlalchemy import func
from .extensions import db
from .models import GenericTask, Incident, WorkOrder

CHART_COLORS = ["#2563eb", "#16a34a", "#f59e0b", "#7c3aed", "#64748b", "#dc2626"]

MAINTENANCE_STATUS_CHART = [
    ("aberta", "Aberta"),
    ("em_andamento", "Em andamento"),
    ("aguardando_terceiro", "Aguardando terceiro"),
    ("em_aprovacao", "Em Aprovação"),
    ("concluida", "Concluida"),
    ("cancelada", "Cancelada"),
]

PRIORITY_CHART = [
    ("baixa", "Baixa"),
    ("media", "Media"),
    ("alta", "Alta"),
    ("urgente", "Urgente"),
]


def _percentages(values):
    total = sum(values)
    if not total:
        return [0 for _ in values]
    return [round((value / total) * 100, 1) for value in values]


def _chart_payload(title, rows):
    labels = [label for _, label, _ in rows]
    values = [value for _, _, value in rows]
    percentages = _percentages(values)
    return {
        "title": title,
        "labels": labels,
        "values": values,
        "percentages": percentages,
        "colors": CHART_COLORS[: len(labels)],
        "total": sum(values),
    }


def _priority_value(raw_priority):
    return "urgente" if raw_priority in {"urgente", "critica"} else raw_priority


def dashboard_chart_data(condominium_id):
    maintenance_counts = dict(db.session.execute(
        db.select(WorkOrder.status, func.count(WorkOrder.id))
        .where(WorkOrder.condominium_id == condominium_id)
        .group_by(WorkOrder.status)
    ).all())

    pending_counts = {"baixa": 0, "media": 0, "alta": 0, "urgente": 0}
    for priority, count in db.session.execute(
        db.select(GenericTask.priority, func.count(GenericTask.id))
        .where(
            GenericTask.condominium_id == condominium_id,
            GenericTask.module == "pendencia",
            GenericTask.status != "concluida",
        )
        .group_by(GenericTask.priority)
    ):
        pending_counts[_priority_value(priority or "media")] += count

    incident_counts = {"baixa": 0, "media": 0, "alta": 0, "urgente": 0}
    for priority, count in db.session.execute(
        db.select(Incident.priority, func.count(Incident.id))
        .where(Incident.condominium_id == condominium_id)
        .group_by(Incident.priority)
    ):
        incident_counts[_priority_value(priority or "media")] += count

    return [
        _chart_payload(
            "Status de Manutenções",
            [(key, label, maintenance_counts.get(key, 0)) for key, label in MAINTENANCE_STATUS_CHART],
        ),
        _chart_payload(
            "Pendências abertas por prioridade",
            [(key, label, pending_counts.get(key, 0)) for key, label in PRIORITY_CHART],
        ),
        _chart_payload(
            "Ocorrências por prioridade",
            [(key, label, incident_counts.get(key, 0)) for key, label in PRIORITY_CHART],
        ),
    ]
