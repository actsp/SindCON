from flask_smorest import abort
from ..extensions import db
from ..models import MaintenanceMovement, WorkOrder, WorkOrderHistory
from ..timezone import local_now

MAINTENANCE_COLUMNS = [
    {"id": "aberta", "status": "aberta", "label": "Aberta", "position": 1},
    {"id": "em_andamento", "status": "em_andamento", "label": "Em andamento", "position": 2},
    {"id": "aguardando_terceiro", "status": "aguardando_terceiro", "label": "Aguardando terceiro", "position": 3},
    {"id": "em_aprovacao", "status": "em_aprovacao", "label": "Em Aprovação", "position": 4},
    {"id": "concluida", "status": "concluida", "label": "Concluída", "position": 5},
    {"id": "cancelada", "status": "cancelada", "label": "Cancelada", "position": 6},
]

MAINTENANCE_STATUS_LABELS = {column["status"]: column["label"] for column in MAINTENANCE_COLUMNS}
MAINTENANCE_COLUMN_IDS = {column["id"] for column in MAINTENANCE_COLUMNS}
LEGACY_STATUS_MAP = {
    "aguardando": "aberta",
    "agendada": "aberta",
}


def normalize_maintenance_status(status):
    status = LEGACY_STATUS_MAP.get(status, status)
    if status not in MAINTENANCE_STATUS_LABELS:
        abort(422, message="Status de manutencao invalido.")
    return status


def normalize_maintenance_column(column_id, status):
    column_id = LEGACY_STATUS_MAP.get(column_id or status, column_id or status)
    if column_id not in MAINTENANCE_COLUMN_IDS:
        abort(422, message="Coluna de Kanban invalida.")
    return column_id


def sync_maintenance_workflow(order, user, status=None, kanban_column_id=None, kanban_position=None, expected_version=None, source="api", note=None):
    if expected_version is not None and order.version != expected_version:
        abort(409, message="Versao desatualizada. Recarregue a manutencao antes de mover.")

    old_status = LEGACY_STATUS_MAP.get(order.status, order.status)
    old_column_id = LEGACY_STATUS_MAP.get(order.kanban_column_id or order.status, order.kanban_column_id or order.status)
    old_position = order.kanban_position or 0

    new_status = normalize_maintenance_status(status or old_status)
    new_column_id = normalize_maintenance_column(kanban_column_id or new_status, new_status)
    new_position = int(kanban_position if kanban_position is not None else old_position)

    order.status = new_status
    order.kanban_column_id = new_column_id
    order.kanban_position = max(new_position, 0)
    order.version = (order.version or 0) + 1

    if new_status == "em_andamento" and not order.started_at:
        order.started_at = local_now()
    if new_status == "concluida" and not order.completed_at:
        order.completed_at = local_now()
    if new_status != "concluida":
        order.completed_at = None

    movement = MaintenanceMovement(
        maintenance_id=order.id,
        condominium_id=order.condominium_id,
        user_id=user.id,
        from_status=old_status,
        to_status=new_status,
        from_column_id=old_column_id,
        to_column_id=new_column_id,
        from_position=old_position,
        to_position=order.kanban_position,
        version=order.version,
        source=source,
        note=note,
    )
    db.session.add(movement)
    db.session.add(WorkOrderHistory(
        work_order_id=order.id,
        user_id=user.id,
        event="Movimento de manutencao",
        old_value=old_status,
        new_value=new_status,
    ))
    return movement
