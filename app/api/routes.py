from flask import g, request
from flask.views import MethodView
from flask_login import current_user
from flask_smorest import Blueprint, abort
from marshmallow import Schema, fields, validate, validates_schema, ValidationError
from sqlalchemy import func
from ..extensions import db
from ..timezone import local_now
from ..models import (
    ApiToken,
    Asset,
    AutomationEvent,
    CalendarEvent,
    GenericTask,
    Incident,
    KnowledgeBase,
    Location,
    MaintenanceMovement,
    PreventivePlan,
    Supplier,
    Unit,
    User,
    WebhookSubscription,
    WorkOrder,
    WorkOrderHistory,
)
from ..maintenance.service import MAINTENANCE_COLUMNS, sync_maintenance_workflow
from ..maintenance.prioritization import calculate_maintenance_priorities, calculate_maintenance_priority, operational_sort_key

blp = Blueprint("api_v1", "api_v1", url_prefix="/api/v1", description="API operacional e de automacao")

STATUS_VALUES = ["aberta", "em_andamento", "aguardando_terceiro", "em_aprovacao", "concluida", "cancelada"]
PRIORITY_VALUES = ["baixa", "media", "alta", "critica"]
TASK_MODULES = ["pendencia", "demanda", "compra"]


class UserSchema(Schema):
    id = fields.Int(dump_only=True)
    name = fields.Str(required=True)
    email = fields.Email(required=True)
    phone = fields.Str(allow_none=True)
    role = fields.Str(load_default="morador")
    active = fields.Bool(load_default=True)


class UnitSchema(Schema):
    id = fields.Int(dump_only=True)
    tower = fields.Str(allow_none=True)
    number = fields.Str(required=True)
    resident_name = fields.Str(allow_none=True)
    resident_email = fields.Email(allow_none=True)
    resident_phone = fields.Str(allow_none=True)


class LocationSchema(Schema):
    id = fields.Int(dump_only=True)
    name = fields.Str(required=True)
    description = fields.Str(allow_none=True)


class SupplierSchema(Schema):
    id = fields.Int(dump_only=True)
    name = fields.Str(required=True)
    document = fields.Str(allow_none=True)
    email = fields.Email(allow_none=True)
    phone = fields.Str(allow_none=True)
    specialty = fields.Str(allow_none=True)
    rating = fields.Decimal(as_string=True, allow_none=True)
    sla_hours = fields.Int(load_default=24)
    active = fields.Bool(load_default=True)


class AssetSchema(Schema):
    id = fields.Int(dump_only=True)
    location_id = fields.Int(allow_none=True)
    name = fields.Str(required=True)
    category = fields.Str(allow_none=True)
    serial_number = fields.Str(allow_none=True)
    manufacturer = fields.Str(allow_none=True)
    warranty_end = fields.Date(allow_none=True)
    next_maintenance_date = fields.Date(allow_none=True)
    qr_token = fields.Str(dump_only=True)
    active = fields.Bool(load_default=True)


class WorkOrderSchema(Schema):
    id = fields.Int(dump_only=True)
    title = fields.Str(required=True)
    service_type = fields.Str(required=True)
    category = fields.Str(load_default="corretiva")
    description = fields.Str(required=True)
    location_id = fields.Int(allow_none=True)
    location_name = fields.Str(allow_none=True)
    asset_id = fields.Int(allow_none=True)
    asset_name = fields.Str(allow_none=True)
    assigned_to_id = fields.Int(allow_none=True)
    responsible_name = fields.Str(allow_none=True)
    responsible_type = fields.Str(load_default="nao_atribuido", validate=validate.OneOf(["usuario", "construtora", "nao_atribuido"]))
    supplier_id = fields.Int(allow_none=True)
    supplier_name = fields.Str(allow_none=True)
    priority = fields.Str(load_default="media", validate=validate.OneOf(PRIORITY_VALUES))
    status = fields.Str(load_default="aberta", validate=validate.OneOf(STATUS_VALUES))
    kanban_column_id = fields.Str(dump_only=True)
    kanban_position = fields.Int(dump_only=True)
    version = fields.Int(dump_only=True)
    scheduled_date = fields.Date(allow_none=True)
    due_date = fields.Date(allow_none=True)
    operational_priority = fields.Method("get_operational_priority", dump_only=True)
    next_maintenance_date = fields.Date(allow_none=True)
    maintenance_criticality = fields.Str(load_default="media", validate=validate.OneOf(["baixa", "media", "alta", "critica"]))
    alert_advance_days = fields.Int(load_default=15, validate=validate.Range(min=0))
    estimated_cost = fields.Decimal(as_string=True, allow_none=True)
    actual_cost = fields.Decimal(as_string=True, allow_none=True)
    material_status = fields.Str(allow_none=True)
    execution_notes = fields.Str(allow_none=True)
    requires_purchase = fields.Bool(load_default=False)
    is_recurring = fields.Bool(load_default=False)
    is_scheduled = fields.Bool(load_default=False)
    created_at = fields.DateTime(dump_only=True)
    started_at = fields.DateTime(dump_only=True, allow_none=True)
    completed_at = fields.DateTime(dump_only=True, allow_none=True)

    def get_operational_priority(self, obj):
        return calculate_maintenance_priority(obj)


class WorkOrderPatchSchema(Schema):
    title = fields.Str()
    service_type = fields.Str()
    category = fields.Str()
    description = fields.Str()
    location_id = fields.Int()
    location_name = fields.Str(allow_none=True)
    asset_id = fields.Int(allow_none=True)
    asset_name = fields.Str(allow_none=True)
    assigned_to_id = fields.Int(allow_none=True)
    responsible_name = fields.Str(allow_none=True)
    responsible_type = fields.Str(validate=validate.OneOf(["usuario", "construtora", "nao_atribuido"]))
    supplier_id = fields.Int(allow_none=True)
    supplier_name = fields.Str(allow_none=True)
    priority = fields.Str(validate=validate.OneOf(PRIORITY_VALUES))
    scheduled_date = fields.Date(allow_none=True)
    due_date = fields.Date(allow_none=True)
    next_maintenance_date = fields.Date(allow_none=True)
    maintenance_criticality = fields.Str(validate=validate.OneOf(["baixa", "media", "alta", "critica"]))
    alert_advance_days = fields.Int(validate=validate.Range(min=0))
    estimated_cost = fields.Decimal(as_string=True, allow_none=True)
    actual_cost = fields.Decimal(as_string=True, allow_none=True)
    material_status = fields.Str(allow_none=True)
    execution_notes = fields.Str(allow_none=True)
    requires_purchase = fields.Bool()
    is_recurring = fields.Bool()
    is_scheduled = fields.Bool()


class StatusSchema(Schema):
    status = fields.Str(required=True, validate=validate.OneOf(STATUS_VALUES))


class MaintenanceMoveSchema(Schema):
    status = fields.Str(required=True, validate=validate.OneOf(STATUS_VALUES))
    kanban_column_id = fields.Str(allow_none=True)
    kanban_position = fields.Int(load_default=0, validate=validate.Range(min=0))
    version = fields.Int(required=True)
    note = fields.Str(allow_none=True)


class MaintenanceColumnSchema(Schema):
    id = fields.Str()
    status = fields.Str()
    label = fields.Str()
    position = fields.Int()


class MaintenanceMovementSchema(Schema):
    id = fields.Int()
    maintenance_id = fields.Int()
    user_id = fields.Int()
    from_status = fields.Str(allow_none=True)
    to_status = fields.Str()
    from_column_id = fields.Str(allow_none=True)
    to_column_id = fields.Str()
    from_position = fields.Int(allow_none=True)
    to_position = fields.Int()
    version = fields.Int()
    source = fields.Str()
    note = fields.Str(allow_none=True)
    created_at = fields.DateTime()


class MaintenanceKanbanColumnSchema(Schema):
    id = fields.Str()
    status = fields.Str()
    label = fields.Str()
    position = fields.Int()
    items = fields.List(fields.Nested(WorkOrderSchema))


class MaintenanceKanbanSchema(Schema):
    columns = fields.List(fields.Nested(MaintenanceKanbanColumnSchema))


class PreventivePlanSchema(Schema):
    id = fields.Int(dump_only=True)
    asset_id = fields.Int(required=True)
    title = fields.Str(required=True)
    frequency_days = fields.Int(load_default=30, validate=validate.Range(min=1))
    last_execution = fields.Date(allow_none=True)
    next_execution = fields.Date(required=True)
    checklist = fields.Str(allow_none=True)
    auto_create_order = fields.Bool(load_default=True)
    active = fields.Bool(load_default=True)


class GenericTaskSchema(Schema):
    id = fields.Int(dump_only=True)
    module = fields.Str(required=True, validate=validate.OneOf(TASK_MODULES))
    title = fields.Str(required=True)
    description = fields.Str(allow_none=True)
    priority = fields.Str(load_default="media", validate=validate.OneOf(PRIORITY_VALUES))
    status = fields.Str(load_default="aberta")
    origin = fields.Str(allow_none=True)
    category = fields.Str(allow_none=True)
    due_date = fields.Date(allow_none=True)
    next_action = fields.Str(allow_none=True)
    estimated_value = fields.Decimal(as_string=True, allow_none=True)
    selected_fund = fields.Str(allow_none=True)
    supplier_id = fields.Int(allow_none=True)
    assigned_to_id = fields.Int(allow_none=True)


class IncidentSchema(Schema):
    id = fields.Int(dump_only=True)
    incident_type = fields.Str(required=True)
    status = fields.Str(load_default="aberta")
    priority = fields.Str(load_default="media", validate=validate.OneOf(["baixa", "media", "alta", "urgente", "critica"]))
    occurred_date = fields.Date(required=True)
    occurred_time = fields.Time(allow_none=True)
    description = fields.Str(required=True)
    location = fields.Str(allow_none=True)
    unit = fields.Str(allow_none=True)
    resident = fields.Str(allow_none=True)
    visitor_provider = fields.Str(allow_none=True)
    verbal_warning = fields.Bool(load_default=False)
    written_warning = fields.Bool(load_default=False)
    fine = fields.Bool(load_default=False)
    internal_notes = fields.Str(allow_none=True)


class KnowledgeBaseSchema(Schema):
    id = fields.Int(dump_only=True)
    title = fields.Str(required=True)
    category = fields.Str(allow_none=True)
    content = fields.Str(allow_none=True)
    file_path = fields.Str(allow_none=True)
    version = fields.Str(load_default="1.0")
    active = fields.Bool(load_default=True)


class CalendarEventSchema(Schema):
    id = fields.Int(dump_only=True)
    title = fields.Str(required=True)
    event_type = fields.Str(load_default="geral")
    start_at = fields.DateTime(required=True)
    end_at = fields.DateTime(allow_none=True)
    location = fields.Str(allow_none=True)
    description = fields.Str(allow_none=True)
    related_type = fields.Str(allow_none=True)
    related_id = fields.Int(allow_none=True)


class ApiTokenCreateSchema(Schema):
    name = fields.Str(required=True)
    scopes = fields.List(fields.Str(), load_default=list)
    expires_at = fields.DateTime(allow_none=True)


class ApiTokenSchema(Schema):
    id = fields.Int(dump_only=True)
    name = fields.Str()
    scopes = fields.List(fields.Str())
    active = fields.Bool()
    last_used_at = fields.DateTime(allow_none=True)
    expires_at = fields.DateTime(allow_none=True)
    token = fields.Str(dump_only=True)


class WebhookSubscriptionSchema(Schema):
    id = fields.Int(dump_only=True)
    name = fields.Str(required=True)
    target_url = fields.Url(required=True)
    events = fields.List(fields.Str(), required=True)
    secret = fields.Str(allow_none=True, load_only=True)
    active = fields.Bool(load_default=True)
    last_delivery_at = fields.DateTime(dump_only=True, allow_none=True)
    last_status = fields.Str(dump_only=True, allow_none=True)

    @validates_schema
    def require_events(self, data, **kwargs):
        if not data.get("events"):
            raise ValidationError("Informe ao menos um evento.", "events")


class AutomationEventSchema(Schema):
    id = fields.Int(dump_only=True)
    event_type = fields.Str(required=True)
    entity_type = fields.Str(required=True)
    entity_id = fields.Int(allow_none=True)
    payload = fields.Dict(load_default=dict)
    status = fields.Str(dump_only=True)
    attempts = fields.Int(dump_only=True)
    processed_at = fields.DateTime(dump_only=True, allow_none=True)
    created_at = fields.DateTime(dump_only=True)


def _bearer_token():
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth.split(None, 1)[1].strip()
    return None


def _token_user(raw_token):
    if not raw_token:
        return None
    now = local_now()
    tokens = db.session.scalars(db.select(ApiToken).where(ApiToken.active.is_(True))).all()
    for token in tokens:
        if token.expires_at and token.expires_at < now:
            continue
        if token.check_token(raw_token):
            token.last_used_at = now
            db.session.commit()
            g.api_token = token
            return token.user
    return None


def api_user():
    if current_user.is_authenticated:
        return current_user
    user = _token_user(_bearer_token())
    if user:
        return user
    abort(401, message="Autenticacao necessaria.")


def tenant_id():
    return api_user().condominium_id


def emit_event(event_type, entity_type, entity_id=None, payload=None):
    event = AutomationEvent(
        condominium_id=tenant_id(),
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=payload or {},
    )
    db.session.add(event)
    return event


def tenant_get(model, item_id):
    item = db.session.get(model, item_id)
    if not item or item.condominium_id != tenant_id():
        abort(404, message="Registro nao encontrado.")
    return item


def apply_patch_data(item, data):
    for key, value in data.items():
        setattr(item, key, value)


def list_query(model, order_by=None):
    stmt = db.select(model).where(model.condominium_id == tenant_id())
    if order_by is not None:
        stmt = stmt.order_by(order_by)
    return db.session.scalars(stmt).all()


@blp.route("/users")
class UserCollection(MethodView):
    @blp.response(200, UserSchema(many=True))
    def get(self):
        return list_query(User, User.name)

    @blp.arguments(UserSchema)
    @blp.response(201, UserSchema)
    def post(self, data):
        user = api_user()
        if user.role not in {"superadmin", "sindico"}:
            abort(403, message="Perfil sem permissao para criar usuarios.")
        obj = User(condominium_id=user.condominium_id, **data)
        obj.set_password("Trocar@123")
        db.session.add(obj)
        emit_event("user.created", "user", payload={"email": obj.email, "role": obj.role})
        db.session.commit()
        return obj


@blp.route("/units")
class UnitCollection(MethodView):
    @blp.response(200, UnitSchema(many=True))
    def get(self):
        return list_query(Unit, Unit.number)

    @blp.arguments(UnitSchema)
    @blp.response(201, UnitSchema)
    def post(self, data):
        obj = Unit(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("unit.created", "unit", payload={"number": obj.number})
        db.session.commit()
        return obj


@blp.route("/locations")
class LocationCollection(MethodView):
    @blp.response(200, LocationSchema(many=True))
    def get(self):
        return list_query(Location, Location.name)

    @blp.arguments(LocationSchema)
    @blp.response(201, LocationSchema)
    def post(self, data):
        obj = Location(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("location.created", "location", payload={"name": obj.name})
        db.session.commit()
        return obj


@blp.route("/suppliers")
class SupplierCollection(MethodView):
    @blp.response(200, SupplierSchema(many=True))
    def get(self):
        return list_query(Supplier, Supplier.name)

    @blp.arguments(SupplierSchema)
    @blp.response(201, SupplierSchema)
    def post(self, data):
        obj = Supplier(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("supplier.created", "supplier", payload={"name": obj.name})
        db.session.commit()
        return obj


@blp.route("/assets")
class AssetCollection(MethodView):
    @blp.response(200, AssetSchema(many=True))
    def get(self):
        return list_query(Asset, Asset.name)

    @blp.arguments(AssetSchema)
    @blp.response(201, AssetSchema)
    def post(self, data):
        from uuid import uuid4

        obj = Asset(condominium_id=tenant_id(), qr_token=uuid4().hex, **data)
        db.session.add(obj)
        emit_event("asset.created", "asset", payload={"name": obj.name})
        db.session.commit()
        return obj


@blp.route("/assets/<int:item_id>")
class AssetItem(MethodView):
    @blp.response(200, AssetSchema)
    def get(self, item_id):
        return tenant_get(Asset, item_id)

    @blp.arguments(AssetSchema(partial=True))
    @blp.response(200, AssetSchema)
    def patch(self, data, item_id):
        obj = tenant_get(Asset, item_id)
        apply_patch_data(obj, data)
        emit_event("asset.updated", "asset", obj.id, data)
        db.session.commit()
        return obj


@blp.route("/work-orders")
class WorkOrderCollection(MethodView):
    @blp.response(200, WorkOrderSchema(many=True))
    def get(self):
        status = request.args.get("status")
        priority = request.args.get("priority")
        stmt = db.select(WorkOrder).where(WorkOrder.condominium_id == tenant_id())
        if status:
            stmt = stmt.where(WorkOrder.status == status)
        if priority:
            stmt = stmt.where(WorkOrder.priority == priority)
        return db.session.scalars(stmt.order_by(WorkOrder.created_at.desc())).all()

    @blp.arguments(WorkOrderSchema)
    @blp.response(201, WorkOrderSchema)
    def post(self, data):
        user = api_user()
        status = data.pop("status", "aberta")
        next_position = db.session.scalar(
            db.select(func.max(WorkOrder.kanban_position)).where(
                WorkOrder.condominium_id == user.condominium_id,
                WorkOrder.kanban_column_id == status,
            )
        )
        order = WorkOrder(
            condominium_id=user.condominium_id,
            author_id=user.id,
            status=status,
            kanban_column_id=status,
            kanban_position=(next_position or 0) + 1,
            version=1,
            **data,
        )
        if status == "em_andamento":
            order.started_at = local_now()
        if status == "concluida":
            order.started_at = order.started_at or local_now()
            order.completed_at = local_now()
        db.session.add(order)
        db.session.flush()
        db.session.add(WorkOrderHistory(work_order_id=order.id, user_id=user.id, event="Manutenção criada via API", new_value=order.status))
        emit_event("work_order.created", "work_order", order.id, {"title": order.title, "priority": order.priority})
        db.session.commit()
        return order


@blp.route("/work-orders/<int:order_id>")
class WorkOrderItem(MethodView):
    @blp.response(200, WorkOrderSchema)
    def get(self, order_id):
        return tenant_get(WorkOrder, order_id)

    @blp.arguments(WorkOrderPatchSchema)
    @blp.response(200, WorkOrderSchema)
    def patch(self, data, order_id):
        order = tenant_get(WorkOrder, order_id)
        apply_patch_data(order, data)
        emit_event("work_order.updated", "work_order", order.id, data)
        db.session.commit()
        return order


@blp.route("/work-orders/<int:order_id>/status")
class WorkOrderStatus(MethodView):
    @blp.arguments(StatusSchema)
    @blp.response(200, WorkOrderSchema)
    def patch(self, data, order_id):
        user = api_user()
        order = tenant_get(WorkOrder, order_id)
        old = order.status
        sync_maintenance_workflow(order, user, status=data["status"], kanban_column_id=data["status"], kanban_position=order.kanban_position, source="api")
        emit_event("work_order.status_changed", "work_order", order.id, {"old_status": old, "new_status": order.status})
        db.session.commit()
        return order


@blp.route("/maintenances/kanban/columns")
class MaintenanceKanbanColumns(MethodView):
    @blp.response(200, MaintenanceColumnSchema(many=True))
    def get(self):
        api_user()
        return MAINTENANCE_COLUMNS


@blp.route("/maintenances/kanban")
class MaintenanceKanban(MethodView):
    @blp.response(200, MaintenanceKanbanSchema)
    def get(self):
        cid = tenant_id()
        orders = db.session.scalars(
            db.select(WorkOrder)
            .where(WorkOrder.condominium_id == cid)
            .order_by(WorkOrder.kanban_column_id, WorkOrder.kanban_position, WorkOrder.created_at.desc())
        ).all()
        priorities = calculate_maintenance_priorities(orders)
        columns = []
        for column in MAINTENANCE_COLUMNS:
            column_orders = [
                order for order in orders
                if order.kanban_column_id == column["id"] or order.status == column["status"]
            ]
            columns.append({
                **column,
                "items": sorted(column_orders, key=lambda order: operational_sort_key(order, priorities)),
            })
        return {"columns": columns}


@blp.route("/maintenances/<int:maintenance_id>/move")
class MaintenanceMove(MethodView):
    @blp.arguments(MaintenanceMoveSchema)
    @blp.response(200, WorkOrderSchema)
    def patch(self, data, maintenance_id):
        user = api_user()
        order = tenant_get(WorkOrder, maintenance_id)
        old = order.status
        sync_maintenance_workflow(
            order,
            user,
            status=data["status"],
            kanban_column_id=data.get("kanban_column_id") or data["status"],
            kanban_position=data.get("kanban_position", 0),
            expected_version=data["version"],
            source="kanban",
            note=data.get("note"),
        )
        emit_event("maintenance.moved", "maintenance", order.id, {
            "old_status": old,
            "new_status": order.status,
            "kanban_column_id": order.kanban_column_id,
            "kanban_position": order.kanban_position,
            "version": order.version,
        })
        db.session.commit()
        return order


@blp.route("/maintenances/<int:maintenance_id>/movements")
class MaintenanceMovements(MethodView):
    @blp.response(200, MaintenanceMovementSchema(many=True))
    def get(self, maintenance_id):
        order = tenant_get(WorkOrder, maintenance_id)
        return db.session.scalars(
            db.select(MaintenanceMovement)
            .where(MaintenanceMovement.maintenance_id == order.id)
            .order_by(MaintenanceMovement.created_at.desc())
        ).all()


@blp.route("/preventive-plans")
class PreventivePlanCollection(MethodView):
    @blp.response(200, PreventivePlanSchema(many=True))
    def get(self):
        return list_query(PreventivePlan, PreventivePlan.next_execution)

    @blp.arguments(PreventivePlanSchema)
    @blp.response(201, PreventivePlanSchema)
    def post(self, data):
        obj = PreventivePlan(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("preventive_plan.created", "preventive_plan", payload={"title": obj.title})
        db.session.commit()
        return obj


@blp.route("/tasks")
class TaskCollection(MethodView):
    @blp.response(200, GenericTaskSchema(many=True))
    def get(self):
        module = request.args.get("module")
        stmt = db.select(GenericTask).where(GenericTask.condominium_id == tenant_id())
        if module:
            stmt = stmt.where(GenericTask.module == module)
        return db.session.scalars(stmt.order_by(GenericTask.created_at.desc())).all()

    @blp.arguments(GenericTaskSchema)
    @blp.response(201, GenericTaskSchema)
    def post(self, data):
        obj = GenericTask(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("task.created", "task", payload={"module": obj.module, "title": obj.title})
        db.session.commit()
        return obj


@blp.route("/incidents")
class IncidentCollection(MethodView):
    @blp.response(200, IncidentSchema(many=True))
    def get(self):
        return list_query(Incident, Incident.created_at.desc())

    @blp.arguments(IncidentSchema)
    @blp.response(201, IncidentSchema)
    def post(self, data):
        obj = Incident(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("incident.created", "incident", payload={"type": obj.incident_type})
        db.session.commit()
        return obj


@blp.route("/knowledge-base")
class KnowledgeBaseCollection(MethodView):
    @blp.response(200, KnowledgeBaseSchema(many=True))
    def get(self):
        return list_query(KnowledgeBase, KnowledgeBase.title)

    @blp.arguments(KnowledgeBaseSchema)
    @blp.response(201, KnowledgeBaseSchema)
    def post(self, data):
        obj = KnowledgeBase(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("knowledge.created", "knowledge", payload={"title": obj.title})
        db.session.commit()
        return obj


@blp.route("/calendar-events")
class CalendarEventCollection(MethodView):
    @blp.response(200, CalendarEventSchema(many=True))
    def get(self):
        return list_query(CalendarEvent, CalendarEvent.start_at)

    @blp.arguments(CalendarEventSchema)
    @blp.response(201, CalendarEventSchema)
    def post(self, data):
        obj = CalendarEvent(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("calendar_event.created", "calendar_event", payload={"title": obj.title})
        db.session.commit()
        return obj


@blp.route("/api-tokens")
class ApiTokenCollection(MethodView):
    @blp.response(200, ApiTokenSchema(many=True))
    def get(self):
        return list_query(ApiToken, ApiToken.created_at.desc())

    @blp.arguments(ApiTokenCreateSchema)
    @blp.response(201, ApiTokenSchema)
    def post(self, data):
        user = api_user()
        raw = ApiToken.generate_secret()
        token = ApiToken(condominium_id=user.condominium_id, user_id=user.id, name=data["name"], scopes=data.get("scopes") or [], expires_at=data.get("expires_at"))
        token.set_token(raw)
        db.session.add(token)
        emit_event("api_token.created", "api_token", payload={"name": token.name})
        db.session.commit()
        result = ApiTokenSchema().dump(token)
        result["token"] = raw
        return result


@blp.route("/webhooks")
class WebhookCollection(MethodView):
    @blp.response(200, WebhookSubscriptionSchema(many=True))
    def get(self):
        return list_query(WebhookSubscription, WebhookSubscription.created_at.desc())

    @blp.arguments(WebhookSubscriptionSchema)
    @blp.response(201, WebhookSubscriptionSchema)
    def post(self, data):
        obj = WebhookSubscription(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        emit_event("webhook.created", "webhook", payload={"name": obj.name, "events": obj.events})
        db.session.commit()
        return obj


@blp.route("/automation-events")
class AutomationEventCollection(MethodView):
    @blp.response(200, AutomationEventSchema(many=True))
    def get(self):
        status = request.args.get("status")
        stmt = db.select(AutomationEvent).where(AutomationEvent.condominium_id == tenant_id())
        if status:
            stmt = stmt.where(AutomationEvent.status == status)
        return db.session.scalars(stmt.order_by(AutomationEvent.created_at.desc())).all()

    @blp.arguments(AutomationEventSchema)
    @blp.response(201, AutomationEventSchema)
    def post(self, data):
        obj = AutomationEvent(condominium_id=tenant_id(), **data)
        db.session.add(obj)
        db.session.commit()
        return obj
