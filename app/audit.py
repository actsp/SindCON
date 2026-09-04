from datetime import date, datetime, time
from decimal import Decimal
from flask import g, has_request_context, request
from flask_login import current_user
from sqlalchemy import event, inspect
from .extensions import db
from .models import (
    ApiToken,
    Asset,
    Attachment,
    AuditLog,
    AutomationRule,
    CalendarEvent,
    FacialAccessLog,
    FacialGuest,
    GenericTask,
    Incident,
    KnowledgeBase,
    Location,
    LoginHistory,
    MaintenanceMovement,
    PreventivePlan,
    Supplier,
    ThirdPartyCheckIn,
    ThirdPartyWorker,
    Unit,
    User,
    WebhookSubscription,
    WasteRecord,
    ThirdPartyCheckIn,
    ThirdPartyWorker,
    WorkOrder,
    WorkOrderComment,
    WorkOrderHistory,
)

ADMIN_ROLES = {"superadmin", "sindico"}
SENSITIVE_FIELDS = {"password_hash", "token_hash", "secret", "ai_analysis", "photo_protected"}
AUDITED_TYPES = (
    ApiToken,
    Asset,
    Attachment,
    AutomationRule,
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
    WasteRecord,
    FacialAccessLog,
    FacialGuest,
    WorkOrder,
    WorkOrderComment,
    WorkOrderHistory,
)


def is_admin(user=None):
    user = user or current_user
    return bool(getattr(user, "is_authenticated", False) and user.role in ADMIN_ROLES)


def request_ip():
    if not has_request_context():
        return None
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return request.remote_addr


def request_user_agent():
    if not has_request_context():
        return None
    return (request.headers.get("User-Agent") or "")[:255]


def audit_user():
    if has_request_context() and current_user.is_authenticated:
        return current_user
    token = getattr(g, "api_token", None) if has_request_context() else None
    return getattr(token, "user", None)


def log_audit(action, module=None, entity_type=None, entity_id=None, record_label=None, details=None, user=None, commit=False):
    user = user or audit_user()
    event = AuditLog(
        condominium_id=getattr(user, "condominium_id", None),
        user_id=getattr(user, "id", None),
        action=action,
        module=module,
        entity_type=entity_type,
        entity_id=entity_id,
        record_label=(record_label or "")[:180] or None,
        ip_address=request_ip(),
        user_agent=request_user_agent(),
        method=request.method if has_request_context() else None,
        path=request.full_path[:500].rstrip("?") if has_request_context() else None,
        details=details or {},
    )
    db.session.add(event)
    if commit:
        db.session.commit()
    return event


def log_login(email, success, user=None, failure_reason=None):
    event = LoginHistory(
        condominium_id=getattr(user, "condominium_id", None),
        user_id=getattr(user, "id", None),
        email=(email or "").lower().strip(),
        success=success,
        ip_address=request_ip(),
        user_agent=request_user_agent(),
        failure_reason=failure_reason,
    )
    db.session.add(event)
    return event


def json_value(value):
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return "<bytes>"
    return value


def object_label(obj):
    for attr in ("title", "name", "email", "incident_type", "number", "filename"):
        value = getattr(obj, attr, None)
        if value:
            return str(value)[:180]
    return f"{obj.__class__.__name__} #{getattr(obj, 'id', '')}".strip()


def object_module(obj):
    if isinstance(obj, WorkOrder):
        return "maintenance"
    if isinstance(obj, (GenericTask, Incident, CalendarEvent, Supplier, Asset, KnowledgeBase, Location, Unit, WasteRecord, ThirdPartyCheckIn, ThirdPartyWorker, FacialAccessLog, FacialGuest)):
        return "operations"
    if isinstance(obj, User):
        return "admin"
    if isinstance(obj, (ApiToken, WebhookSubscription, AutomationRule)):
        return "automation"
    if isinstance(obj, (WorkOrderComment, WorkOrderHistory, MaintenanceMovement)):
        return "maintenance"
    return obj.__class__.__name__.lower()


def object_snapshot(obj):
    data = {}
    state = inspect(obj)
    for column in state.mapper.column_attrs:
        key = column.key
        if key in SENSITIVE_FIELDS:
            data[key] = "***"
        else:
            data[key] = json_value(getattr(obj, key, None))
    return data


def object_changes(obj):
    changes = {}
    state = inspect(obj)
    for attr in state.mapper.column_attrs:
        key = attr.key
        if key in SENSITIVE_FIELDS:
            continue
        history = state.attrs[key].history
        if not history.has_changes():
            continue
        old = history.deleted[0] if history.deleted else None
        new = history.added[0] if history.added else getattr(obj, key, None)
        changes[key] = {"old": json_value(old), "new": json_value(new)}
    return changes


def is_audited_object(obj):
    return isinstance(obj, AUDITED_TYPES) and not isinstance(obj, (AuditLog, LoginHistory))


def capture_audit_entries(session, flush_context, instances):
    if session.info.get("_audit_in_progress"):
        return
    user = audit_user()
    if not user:
        return

    entries = []
    for obj in session.new:
        if is_audited_object(obj):
            entries.append({"action": "record.created", "obj": obj, "details": {"values": object_snapshot(obj)}})
    for obj in session.dirty:
        if is_audited_object(obj) and session.is_modified(obj, include_collections=False):
            changes = object_changes(obj)
            if changes:
                entries.append({"action": "record.updated", "obj": obj, "details": {"changed": changes}})
    for obj in session.deleted:
        if is_audited_object(obj):
            entries.append({"action": "record.deleted", "obj": obj, "details": {"values": object_snapshot(obj)}})
    if entries:
        session.info.setdefault("_pending_audit_entries", []).extend(entries)


def write_audit_entries(session, flush_context):
    entries = session.info.pop("_pending_audit_entries", [])
    if not entries:
        return
    user = audit_user()
    if not user:
        return

    session.info["_audit_in_progress"] = True
    try:
        for entry in entries:
            obj = entry["obj"]
            session.add(AuditLog(
                condominium_id=getattr(obj, "condominium_id", getattr(user, "condominium_id", None)),
                user_id=getattr(user, "id", None),
                action=entry["action"],
                module=object_module(obj),
                entity_type=obj.__class__.__name__,
                entity_id=getattr(obj, "id", None),
                record_label=object_label(obj),
                ip_address=request_ip(),
                user_agent=request_user_agent(),
                method=request.method if has_request_context() else None,
                path=request.full_path[:500].rstrip("?") if has_request_context() else None,
                details=entry["details"],
            ))
    finally:
        session.info["_audit_in_progress"] = False


def register_audit_listeners():
    if getattr(db.session, "_sindcon_audit_registered", False):
        return
    event.listen(db.session, "before_flush", capture_audit_entries)
    event.listen(db.session, "after_flush_postexec", write_audit_entries)
    db.session._sindcon_audit_registered = True
