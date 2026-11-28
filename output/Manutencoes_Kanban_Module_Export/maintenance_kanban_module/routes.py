from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from sqlalchemy import func

from .models import make_maintenance_models
from .service import (
    MAINTENANCE_COLUMNS,
    MAINTENANCE_STATUS_LABELS,
    MaintenanceWorkflowError,
    kanban_payload,
    normalize_status,
    sync_maintenance_workflow,
)


def identity_decorator(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        return view(*args, **kwargs)

    return wrapper


def parse_date(value):
    return date.fromisoformat(value) if value else None


def parse_money(value):
    raw = str(value or "").strip().replace("R$", "").replace(" ", "")
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    return Decimal(raw) if raw else None


def create_maintenance_blueprint(
    *,
    db,
    login_required_decorator=None,
    condominium_id_getter=None,
    user_id_getter=None,
    template_name="maintenance/index.html",
):
    blueprint = Blueprint("maintenance_kanban", __name__, template_folder="../templates", static_folder="../static")
    WorkOrder, MaintenanceMovement = make_maintenance_models(db)
    protect = login_required_decorator or identity_decorator

    def condominium_id():
        return condominium_id_getter() if condominium_id_getter else 1

    def user_id():
        return user_id_getter() if user_id_getter else None

    def base_query():
        return db.select(WorkOrder).where(WorkOrder.condominium_id == condominium_id())

    def get_order_or_404(order_id):
        order = db.session.get(WorkOrder, order_id)
        if not order or order.condominium_id != condominium_id():
            abort(404)
        return order

    def next_position(column_id):
        current = db.session.scalar(
            db.select(func.max(WorkOrder.kanban_position)).where(
                WorkOrder.condominium_id == condominium_id(),
                WorkOrder.kanban_column_id == column_id,
            )
        )
        return (current or 0) + 1

    def serialize_order(order):
        return {
            "id": order.id,
            "title": order.title,
            "description": order.description,
            "priority": order.priority,
            "status": order.status,
            "kanban_column_id": order.kanban_column_id,
            "kanban_position": order.kanban_position,
            "version": order.version,
            "location_name": order.location_name,
            "responsible_name": order.responsible_name,
            "due_date": order.due_date.isoformat() if order.due_date else None,
        }

    @blueprint.route("/", methods=["GET", "POST"])
    @protect
    def index():
        if request.method == "POST":
            try:
                status = normalize_status(request.form.get("status") or "aberta")
                order = WorkOrder(
                    condominium_id=condominium_id(),
                    title=request.form["title"].strip(),
                    description=(request.form.get("description") or "").strip(),
                    category=request.form.get("category") or "corretiva",
                    service_type=request.form.get("service_type") or "manutencao",
                    location_name=(request.form.get("location_name") or "").strip() or None,
                    asset_name=(request.form.get("asset_name") or "").strip() or None,
                    responsible_name=(request.form.get("responsible_name") or "").strip() or None,
                    supplier_name=(request.form.get("supplier_name") or "").strip() or None,
                    priority=request.form.get("priority") or "media",
                    status=status,
                    kanban_column_id=status,
                    kanban_position=next_position(status),
                    version=1,
                    scheduled_date=parse_date(request.form.get("scheduled_date")),
                    due_date=parse_date(request.form.get("due_date")),
                    estimated_cost=parse_money(request.form.get("estimated_cost")),
                )
            except (InvalidOperation, ValueError, KeyError) as exc:
                flash(f"Dados invalidos: {exc}", "danger")
                return redirect(url_for("maintenance_kanban.index"))
            db.session.add(order)
            db.session.commit()
            flash("Manutencao cadastrada.", "success")
            return redirect(url_for("maintenance_kanban.index", view="kanban"))

        status = (request.args.get("status") or "").strip()
        stmt = base_query()
        if status:
            stmt = stmt.where(WorkOrder.status == status)
        orders = db.session.scalars(
            stmt.order_by(WorkOrder.kanban_column_id, WorkOrder.kanban_position, WorkOrder.created_at.desc())
        ).all()
        return render_template(
            template_name,
            orders=orders,
            columns=MAINTENANCE_COLUMNS,
            board=kanban_payload(orders),
            status_labels=MAINTENANCE_STATUS_LABELS,
            active_status=status,
            preferred_view=request.args.get("view", "kanban"),
        )

    @blueprint.post("/<int:order_id>/editar")
    @protect
    def edit(order_id):
        order = get_order_or_404(order_id)
        try:
            old_status = order.status
            new_status = normalize_status(request.form.get("status") or old_status)
            order.title = request.form["title"].strip()
            order.description = (request.form.get("description") or "").strip()
            order.category = request.form.get("category") or order.category
            order.service_type = request.form.get("service_type") or order.service_type
            order.location_name = (request.form.get("location_name") or "").strip() or None
            order.asset_name = (request.form.get("asset_name") or "").strip() or None
            order.responsible_name = (request.form.get("responsible_name") or "").strip() or None
            order.supplier_name = (request.form.get("supplier_name") or "").strip() or None
            order.priority = request.form.get("priority") or order.priority
            order.scheduled_date = parse_date(request.form.get("scheduled_date"))
            order.due_date = parse_date(request.form.get("due_date"))
            order.estimated_cost = parse_money(request.form.get("estimated_cost"))
            if new_status != old_status:
                sync_maintenance_workflow(
                    db,
                    MaintenanceMovement,
                    order,
                    user_id=user_id(),
                    status=new_status,
                    kanban_column_id=new_status,
                    kanban_position=next_position(new_status),
                    expected_version=int(request.form.get("version") or order.version),
                    source="form",
                )
            else:
                order.version = (order.version or 0) + 1
            db.session.commit()
        except (InvalidOperation, ValueError, MaintenanceWorkflowError) as exc:
            db.session.rollback()
            flash(str(exc), "danger")
            return redirect(url_for("maintenance_kanban.index"))
        flash("Manutencao atualizada.", "success")
        return redirect(url_for("maintenance_kanban.index"))

    @blueprint.post("/<int:order_id>/excluir")
    @protect
    def delete(order_id):
        order = get_order_or_404(order_id)
        db.session.execute(
            db.delete(MaintenanceMovement).where(MaintenanceMovement.maintenance_id == order.id)
        )
        db.session.delete(order)
        db.session.commit()
        flash("Manutencao excluida.", "success")
        return redirect(url_for("maintenance_kanban.index"))

    @blueprint.post("/<int:order_id>/status")
    @protect
    def update_status(order_id):
        order = get_order_or_404(order_id)
        try:
            status = request.form.get("status")
            sync_maintenance_workflow(
                db,
                MaintenanceMovement,
                order,
                user_id=user_id(),
                status=status,
                kanban_column_id=status,
                kanban_position=next_position(status),
                expected_version=int(request.form.get("version") or order.version),
                source="table",
            )
            db.session.commit()
        except MaintenanceWorkflowError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
        return redirect(url_for("maintenance_kanban.index", view="table"))

    @blueprint.patch("/api/<int:order_id>/move")
    @protect
    def move(order_id):
        order = get_order_or_404(order_id)
        payload = request.get_json(silent=True) or {}
        try:
            movement = sync_maintenance_workflow(
                db,
                MaintenanceMovement,
                order,
                user_id=user_id(),
                status=payload.get("status"),
                kanban_column_id=payload.get("kanban_column_id"),
                kanban_position=payload.get("kanban_position"),
                expected_version=payload.get("version"),
                source="kanban",
                note=payload.get("note"),
            )
            db.session.commit()
        except MaintenanceWorkflowError as exc:
            db.session.rollback()
            return jsonify({"ok": False, "error": str(exc)}), exc.status_code
        return jsonify({"ok": True, **serialize_order(order), "movement_id": movement.id})

    @blueprint.get("/api/columns")
    @protect
    def columns_api():
        return jsonify({"ok": True, "columns": MAINTENANCE_COLUMNS})

    @blueprint.get("/api/board")
    @protect
    def board_api():
        orders = db.session.scalars(base_query().order_by(WorkOrder.kanban_column_id, WorkOrder.kanban_position)).all()
        return jsonify(
            {
                "ok": True,
                "columns": [
                    {**column, "items": [serialize_order(item) for item in column["items"]]}
                    for column in kanban_payload(orders)
                ],
            }
        )

    @blueprint.get("/api/<int:order_id>/movements")
    @protect
    def movements(order_id):
        order = get_order_or_404(order_id)
        rows = db.session.scalars(
            db.select(MaintenanceMovement)
            .where(MaintenanceMovement.maintenance_id == order.id)
            .order_by(MaintenanceMovement.created_at.desc())
        ).all()
        return jsonify(
            {
                "ok": True,
                "movements": [
                    {
                        "id": row.id,
                        "from_status": row.from_status,
                        "to_status": row.to_status,
                        "from_column_id": row.from_column_id,
                        "to_column_id": row.to_column_id,
                        "from_position": row.from_position,
                        "to_position": row.to_position,
                        "version": row.version,
                        "source": row.source,
                        "note": row.note,
                        "created_at": row.created_at.isoformat() if row.created_at else None,
                    }
                    for row in rows
                ],
            }
        )

    return blueprint
