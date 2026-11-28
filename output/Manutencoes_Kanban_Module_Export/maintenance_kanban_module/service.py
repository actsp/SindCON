from __future__ import annotations

from datetime import datetime


MAINTENANCE_COLUMNS = [
    {"id": "aberta", "status": "aberta", "label": "Aberta", "position": 1},
    {"id": "em_andamento", "status": "em_andamento", "label": "Em andamento", "position": 2},
    {"id": "aguardando_terceiro", "status": "aguardando_terceiro", "label": "Aguardando terceiro", "position": 3},
    {"id": "em_aprovacao", "status": "em_aprovacao", "label": "Em aprovacao", "position": 4},
    {"id": "concluida", "status": "concluida", "label": "Concluida", "position": 5},
    {"id": "cancelada", "status": "cancelada", "label": "Cancelada", "position": 6},
]
MAINTENANCE_STATUS_LABELS = {column["status"]: column["label"] for column in MAINTENANCE_COLUMNS}
MAINTENANCE_COLUMN_IDS = {column["id"] for column in MAINTENANCE_COLUMNS}
LEGACY_STATUS_MAP = {"aguardando": "aberta", "agendada": "aberta"}


class MaintenanceWorkflowError(ValueError):
    def __init__(self, message, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def normalize_status(status):
    normalized = LEGACY_STATUS_MAP.get(status, status)
    if normalized not in MAINTENANCE_STATUS_LABELS:
        raise MaintenanceWorkflowError("Status de manutencao invalido.")
    return normalized


def normalize_column(column_id, status):
    normalized = LEGACY_STATUS_MAP.get(column_id or status, column_id or status)
    if normalized not in MAINTENANCE_COLUMN_IDS:
        raise MaintenanceWorkflowError("Coluna de Kanban invalida.")
    return normalized


def sync_maintenance_workflow(
    db,
    Movement,
    order,
    *,
    user_id=None,
    status=None,
    kanban_column_id=None,
    kanban_position=None,
    expected_version=None,
    source="kanban",
    note=None,
):
    if expected_version is not None and order.version != expected_version:
        raise MaintenanceWorkflowError(
            "Versao desatualizada. Recarregue a manutencao antes de mover.",
            status_code=409,
        )

    old_status = LEGACY_STATUS_MAP.get(order.status, order.status)
    old_column = LEGACY_STATUS_MAP.get(order.kanban_column_id or order.status, order.kanban_column_id or order.status)
    old_position = order.kanban_position or 0
    new_status = normalize_status(status or old_status)
    new_column = normalize_column(kanban_column_id or new_status, new_status)
    new_position = max(int(kanban_position if kanban_position is not None else old_position), 0)

    order.status = new_status
    order.kanban_column_id = new_column
    order.kanban_position = new_position
    order.version = (order.version or 0) + 1

    now = datetime.now()
    if new_status == "em_andamento" and not order.started_at:
        order.started_at = now
    if new_status == "concluida" and not order.completed_at:
        order.completed_at = now
    if new_status != "concluida":
        order.completed_at = None

    movement = Movement(
        maintenance_id=order.id,
        condominium_id=order.condominium_id,
        user_id=user_id,
        from_status=old_status,
        to_status=new_status,
        from_column_id=old_column,
        to_column_id=new_column,
        from_position=old_position,
        to_position=new_position,
        version=order.version,
        source=source,
        note=note,
    )
    db.session.add(movement)
    return movement


def kanban_payload(orders):
    grouped = {column["id"]: [] for column in MAINTENANCE_COLUMNS}
    for order in orders:
        column_id = LEGACY_STATUS_MAP.get(order.kanban_column_id or order.status, order.kanban_column_id or order.status)
        grouped.setdefault(column_id, []).append(order)
    return [
        {
            **column,
            "items": sorted(
                grouped.get(column["id"], []),
                key=lambda item: (item.kanban_position or 0, item.created_at, item.id),
            ),
        }
        for column in MAINTENANCE_COLUMNS
    ]
