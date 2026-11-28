from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from werkzeug.utils import secure_filename
from ..extensions import db
from ..forms import CommentForm, StatusForm, WorkOrderForm
from ..models import MaintenanceEvidence, MaintenanceResource, Supplier, WorkOrder, WorkOrderComment, WorkOrderHistory
from ..timezone import local_now
from .prioritization import calculate_maintenance_priorities, operational_sort_key
from .service import MAINTENANCE_COLUMNS, MAINTENANCE_STATUS_LABELS, sync_maintenance_workflow

maintenance_bp = Blueprint("maintenance", __name__)


def save_image(file):
    if not file or not file.filename:
        return None
    ext = Path(secure_filename(file.filename)).suffix.lower()
    name = f"{uuid4().hex}{ext}"
    path = Path(current_app.config["UPLOAD_FOLDER"]) / name
    file.save(path)
    return name


EVIDENCE_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".doc", ".docx", ".xls", ".xlsx", ".csv"}


def save_evidence_file(file):
    if not file or not file.filename:
        return None
    safe_name = secure_filename(file.filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in EVIDENCE_EXTENSIONS:
        raise ValueError("Formato de evidencia não permitido.")
    name = f"evidence_{uuid4().hex}{ext}"
    path = Path(current_app.config["UPLOAD_FOLDER"]) / name
    file.save(path)
    return name


def decimal_or_none(value):
    try:
        return Decimal(str(value).replace(",", ".")) if value not in (None, "") else None
    except (InvalidOperation, ValueError):
        raise ValueError("Informe valores numéricos válidos para o recurso.")


def get_order_or_404(order_id):
    order = db.session.get(WorkOrder, order_id)
    if not order or order.condominium_id != current_user.condominium_id:
        abort(404)
    return order


def configure_work_order_form(form):
    suppliers = db.session.scalars(
        db.select(Supplier)
        .where(Supplier.condominium_id == current_user.condominium_id, Supplier.active.is_(True))
        .order_by(Supplier.name)
    ).all()
    form.supplier_id.choices = [(0, "Nenhum fornecedor")] + [(x.id, x.name) for x in suppliers]
    return form


def next_kanban_position(column_id):
    current = db.session.scalar(
        db.select(func.max(WorkOrder.kanban_position)).where(
            WorkOrder.condominium_id == current_user.condominium_id,
            WorkOrder.kanban_column_id == column_id,
        )
    )
    return (current or 0) + 1


def apply_status_timestamps(order):
    if order.status == "em_andamento" and not order.started_at:
        order.started_at = local_now()
    if order.status == "concluida" and not order.completed_at:
        order.completed_at = local_now()
    if order.status != "concluida":
        order.completed_at = None


def responsible_type_from_form(form):
    value = (form.responsible_name.data or "").strip().lower()
    if "construtora" in value:
        return "construtora"
    if value:
        return "usuario"
    return "nao_atribuido"


def maintenance_orders_query():
    stmt = db.select(WorkOrder).where(WorkOrder.condominium_id == current_user.condominium_id)
    status = request.args.get("status")
    if status:
        stmt = stmt.where(WorkOrder.status == status)
    return stmt.order_by(WorkOrder.kanban_column_id, WorkOrder.kanban_position, WorkOrder.created_at.desc())


def render_maintenance_board(preferred_view="table"):
    orders = db.session.scalars(maintenance_orders_query()).all()
    maintenance_priorities = calculate_maintenance_priorities(orders)
    signal_filter = request.args.get("signal", "").strip().lower()
    criticality_filter = request.args.get("criticality", "").strip().lower()
    if signal_filter:
        orders = [order for order in orders if maintenance_priorities[order.id]["code"] == signal_filter]
    if criticality_filter:
        orders = [order for order in orders if maintenance_priorities[order.id]["criticality"] == criticality_filter]
    orders.sort(key=lambda order: operational_sort_key(order, maintenance_priorities))
    return render_template(
        "maintenance/list.html",
        orders=orders,
        maintenance_priorities=maintenance_priorities,
        columns=MAINTENANCE_COLUMNS,
        status_labels=MAINTENANCE_STATUS_LABELS,
        active_status=request.args.get("status"),
        active_signal=signal_filter,
        active_criticality=criticality_filter,
        preferred_view=preferred_view,
    )


@maintenance_bp.route("/ordens")
@login_required
def list_orders():
    return render_maintenance_board(request.args.get("view", "table"))


@maintenance_bp.route("/ordens/nova", methods=["GET", "POST"])
@login_required
def create_order():
    form = WorkOrderForm()
    configure_work_order_form(form)

    if form.validate_on_submit():
        order = WorkOrder(
            condominium_id=current_user.condominium_id,
            location_id=None,
            location_name=form.location_name.data,
            asset_id=None,
            asset_name=form.asset_name.data or None,
            author_id=current_user.id,
            assigned_to_id=None,
            responsible_name=form.responsible_name.data or None,
            responsible_type=responsible_type_from_form(form),
            supplier_id=form.supplier_id.data or None,
            supplier_name=None,
            title=form.title.data,
            service_type=form.service_type.data,
            category=form.category.data,
            description=form.description.data,
            priority=form.priority.data,
            status=form.status.data,
            kanban_column_id=form.status.data,
            kanban_position=next_kanban_position(form.status.data),
            version=1,
            scheduled_date=form.scheduled_date.data,
            due_date=form.due_date.data,
            next_maintenance_date=form.next_maintenance_date.data,
            maintenance_criticality=form.maintenance_criticality.data,
            alert_advance_days=max(form.alert_advance_days.data or 0, 0),
            estimated_cost=form.estimated_cost.data,
            material_status=form.material_status.data or None,
            requires_purchase=form.requires_purchase.data,
            is_recurring=form.is_recurring.data == "1",
            is_scheduled=form.is_scheduled.data == "1",
            cover_image=save_image(form.image.data),
        )
        apply_status_timestamps(order)
        db.session.add(order)
        db.session.flush()
        db.session.add(WorkOrderHistory(work_order_id=order.id, user_id=current_user.id, event="Manutencao criada", new_value=order.status))
        db.session.commit()
        flash("Manutencao registrada.", "success")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    return render_template("maintenance/form.html", form=form, title="Nova manutencao", submit_label="Registrar")


@maintenance_bp.route("/ordens/<int:order_id>/editar", methods=["GET", "POST"])
@login_required
def edit_order(order_id):
    order = get_order_or_404(order_id)
    form = WorkOrderForm(obj=order)
    configure_work_order_form(form)
    if request.method == "GET":
        form.location_name.data = order.location_name or (order.location.name if order.location else "")
        form.asset_name.data = order.asset_name or (order.asset.name if order.asset else "")
        form.supplier_id.data = order.supplier_id or 0
        form.responsible_name.data = order.responsible_name or (order.assigned_to.name if order.assigned_to else "")
        form.status.data = order.status
        form.is_recurring.data = "1" if order.is_recurring else "0"
        form.is_scheduled.data = "1" if order.is_scheduled else "0"

    if form.validate_on_submit():
        order.location_id = None
        order.location_name = form.location_name.data
        order.asset_id = None
        order.asset_name = form.asset_name.data or None
        order.assigned_to_id = None
        order.responsible_name = form.responsible_name.data or None
        order.responsible_type = responsible_type_from_form(form)
        order.supplier_id = form.supplier_id.data or None
        order.supplier_name = None
        order.title = form.title.data
        order.service_type = form.service_type.data
        order.category = form.category.data
        order.description = form.description.data
        order.priority = form.priority.data
        status_changed = order.status != form.status.data
        order.status = form.status.data
        if status_changed:
            order.kanban_column_id = form.status.data
            order.kanban_position = next_kanban_position(form.status.data)
            apply_status_timestamps(order)
        order.scheduled_date = form.scheduled_date.data
        order.due_date = form.due_date.data
        order.next_maintenance_date = form.next_maintenance_date.data
        order.maintenance_criticality = form.maintenance_criticality.data
        order.alert_advance_days = max(form.alert_advance_days.data or 0, 0)
        order.estimated_cost = form.estimated_cost.data
        order.material_status = form.material_status.data or None
        order.requires_purchase = form.requires_purchase.data
        order.is_recurring = form.is_recurring.data == "1"
        order.is_scheduled = form.is_scheduled.data == "1"
        if form.image.data and form.image.data.filename:
            order.cover_image = save_image(form.image.data)
        order.version += 1
        db.session.add(WorkOrderHistory(work_order_id=order.id, user_id=current_user.id, event="Manutencao editada", new_value=f"v{order.version}"))
        db.session.commit()
        flash("Manutencao atualizada.", "success")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    return render_template("maintenance/form.html", form=form, order=order, title="Editar manutencao", submit_label="Salvar alteracoes")


@maintenance_bp.route("/ordens/<int:order_id>/excluir", methods=["POST"])
@login_required
def delete_order(order_id):
    order = get_order_or_404(order_id)
    title = order.title
    db.session.delete(order)
    db.session.commit()
    flash(f"Manutencao '{title}' excluida.", "success")
    return redirect(url_for("maintenance.list_orders"))


@maintenance_bp.route("/ordens/<int:order_id>/status", methods=["POST"])
@login_required
def update_order_status(order_id):
    order = get_order_or_404(order_id)
    sync_maintenance_workflow(
        order,
        current_user,
        status=request.form.get("status"),
        kanban_column_id=request.form.get("status"),
        kanban_position=order.kanban_position,
        expected_version=int(request.form["version"]) if request.form.get("version") else None,
        source="table",
    )
    db.session.commit()
    flash("Status da manutencao atualizado.", "success")
    return redirect(url_for("maintenance.list_orders", view="table"))


@maintenance_bp.route("/ordens/<int:order_id>", methods=["GET", "POST"])
@login_required
def detail(order_id):
    order = get_order_or_404(order_id)
    operational_priority = calculate_maintenance_priorities([order])[order.id]
    suppliers = db.session.scalars(
        db.select(Supplier)
        .where(Supplier.condominium_id == current_user.condominium_id, Supplier.active.is_(True))
        .order_by(Supplier.name)
    ).all()
    comment_form = CommentForm(prefix="comment")
    status_form = StatusForm(prefix="status")
    if comment_form.submit.data and comment_form.validate_on_submit():
        comment = WorkOrderComment(
            work_order_id=order.id,
            user_id=current_user.id,
            message=comment_form.message.data,
            image_path=save_image(comment_form.image.data),
        )
        db.session.add(comment)
        db.session.add(WorkOrderHistory(work_order_id=order.id, user_id=current_user.id, event="Comentario adicionado"))
        db.session.commit()
        flash("Resposta adicionada.", "success")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    if status_form.submit.data and status_form.validate_on_submit():
        sync_maintenance_workflow(order, current_user, status=status_form.status.data, kanban_column_id=status_form.status.data, source="detail")
        db.session.commit()
        flash("Status atualizado.", "success")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    status_form.status.data = order.status
    return render_template("maintenance/detail.html", order=order, comment_form=comment_form, status_form=status_form, operational_priority=operational_priority, suppliers=suppliers)


@maintenance_bp.post("/ordens/<int:order_id>/recursos")
@login_required
def add_resource(order_id):
    order = get_order_or_404(order_id)
    title = request.form.get("title", "").strip()
    if not title:
        flash("Informe o nome do recurso, compra ou serviço.", "danger")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    try:
        quantity = decimal_or_none(request.form.get("quantity")) or Decimal("1")
        unit_cost = decimal_or_none(request.form.get("unit_cost"))
        total_cost = decimal_or_none(request.form.get("total_cost"))
        if total_cost is None and unit_cost is not None:
            total_cost = quantity * unit_cost
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    supplier_id = request.form.get("supplier_id", type=int) or None
    if supplier_id and not db.session.scalar(db.select(Supplier.id).where(Supplier.id == supplier_id, Supplier.condominium_id == current_user.condominium_id)):
        flash("Fornecedor inválido para este condomínio.", "danger")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    resource = MaintenanceResource(
        condominium_id=current_user.condominium_id,
        work_order_id=order.id,
        supplier_id=supplier_id,
        created_by_id=current_user.id,
        resource_type=request.form.get("resource_type") or "compra",
        title=title,
        description=request.form.get("description", "").strip() or None,
        status=request.form.get("resource_status") or "planejado",
        quantity=quantity,
        unit_cost=unit_cost,
        total_cost=total_cost,
    )
    db.session.add(resource)
    db.session.add(WorkOrderHistory(work_order_id=order.id, user_id=current_user.id, event="Recurso vinculado", new_value=title))
    db.session.commit()
    flash("Recurso vinculado à manutenção.", "success")
    return redirect(url_for("maintenance.detail", order_id=order.id))


@maintenance_bp.post("/ordens/<int:order_id>/evidencias")
@login_required
def add_evidence(order_id):
    order = get_order_or_404(order_id)
    title = request.form.get("title", "").strip()
    upload = request.files.get("file")
    if not title or not upload or not upload.filename:
        flash("Informe o título e selecione um arquivo de evidência.", "danger")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    try:
        file_path = save_evidence_file(upload)
        reference_date = date.fromisoformat(request.form["reference_date"]) if request.form.get("reference_date") else None
    except (ValueError, TypeError) as exc:
        flash(str(exc) or "Revise a data da evidência.", "danger")
        return redirect(url_for("maintenance.detail", order_id=order.id))
    evidence = MaintenanceEvidence(
        condominium_id=current_user.condominium_id,
        work_order_id=order.id,
        uploaded_by_id=current_user.id,
        evidence_type=request.form.get("evidence_type") or "documento",
        title=title,
        description=request.form.get("description", "").strip() or None,
        file_path=file_path,
        original_name=secure_filename(upload.filename),
        mime_type=upload.mimetype,
        reference_date=reference_date,
    )
    db.session.add(evidence)
    db.session.add(WorkOrderHistory(work_order_id=order.id, user_id=current_user.id, event="Evidência anexada", new_value=title))
    db.session.commit()
    flash("Evidência anexada à manutenção.", "success")
    return redirect(url_for("maintenance.detail", order_id=order.id))


@maintenance_bp.post("/ordens/<int:order_id>/recursos/<int:resource_id>/excluir")
@login_required
def delete_resource(order_id, resource_id):
    order = get_order_or_404(order_id)
    resource = db.session.scalar(db.select(MaintenanceResource).where(MaintenanceResource.id == resource_id, MaintenanceResource.work_order_id == order.id, MaintenanceResource.condominium_id == current_user.condominium_id))
    if not resource:
        abort(404)
    title = resource.title
    db.session.delete(resource)
    db.session.add(WorkOrderHistory(work_order_id=order.id, user_id=current_user.id, event="Recurso removido", old_value=title))
    db.session.commit()
    flash("Recurso removido.", "success")
    return redirect(url_for("maintenance.detail", order_id=order.id))


@maintenance_bp.post("/ordens/<int:order_id>/evidencias/<int:evidence_id>/excluir")
@login_required
def delete_evidence(order_id, evidence_id):
    order = get_order_or_404(order_id)
    evidence = db.session.scalar(db.select(MaintenanceEvidence).where(MaintenanceEvidence.id == evidence_id, MaintenanceEvidence.work_order_id == order.id, MaintenanceEvidence.condominium_id == current_user.condominium_id))
    if not evidence:
        abort(404)
    title = evidence.title
    db.session.delete(evidence)
    db.session.add(WorkOrderHistory(work_order_id=order.id, user_id=current_user.id, event="Evidência removida", old_value=title))
    db.session.commit()
    flash("Evidência removida.", "success")
    return redirect(url_for("maintenance.detail", order_id=order.id))


@maintenance_bp.route("/kanban")
@login_required
def kanban():
    return render_maintenance_board("kanban")
