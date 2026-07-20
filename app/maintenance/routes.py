from pathlib import Path
from uuid import uuid4
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from werkzeug.utils import secure_filename
from ..extensions import db
from ..forms import CommentForm, StatusForm, WorkOrderForm
from ..models import Asset, Location, Supplier, User, WorkOrder, WorkOrderComment, WorkOrderHistory
from ..timezone import local_now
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


def get_order_or_404(order_id):
    order = db.session.get(WorkOrder, order_id)
    if not order or order.condominium_id != current_user.condominium_id:
        abort(404)
    return order


def configure_work_order_form(form):
    locations = db.session.scalars(db.select(Location).where(Location.condominium_id == current_user.condominium_id)).all()
    assets = db.session.scalars(db.select(Asset).where(Asset.condominium_id == current_user.condominium_id)).all()
    suppliers = db.session.scalars(db.select(Supplier).where(Supplier.condominium_id == current_user.condominium_id)).all()
    users = db.session.scalars(
        db.select(User).where(User.condominium_id == current_user.condominium_id, User.active.is_(True))
    ).all()
    form.location_id.choices = [(x.id, x.name) for x in locations]
    form.asset_id.choices = [(0, "Nenhum")] + [(x.id, x.name) for x in assets]
    form.supplier_id.choices = [(0, "Nenhum")] + [(x.id, x.name) for x in suppliers]
    form.assigned_to_id.choices = [(-1, "Será realizado pela construtora"), (0, "Não atribuído")] + [(x.id, x.name) for x in users]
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
    if form.assigned_to_id.data == -1:
        return "construtora"
    if form.assigned_to_id.data and form.assigned_to_id.data > 0:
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
    return render_template(
        "maintenance/list.html",
        orders=orders,
        columns=MAINTENANCE_COLUMNS,
        status_labels=MAINTENANCE_STATUS_LABELS,
        active_status=request.args.get("status"),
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
            location_id=form.location_id.data,
            asset_id=form.asset_id.data or None,
            author_id=current_user.id,
            assigned_to_id=form.assigned_to_id.data if form.assigned_to_id.data and form.assigned_to_id.data > 0 else None,
            responsible_type=responsible_type_from_form(form),
            supplier_id=form.supplier_id.data or None,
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
        form.asset_id.data = order.asset_id or 0
        form.supplier_id.data = order.supplier_id or 0
        form.assigned_to_id.data = -1 if order.responsible_type == "construtora" else (order.assigned_to_id or 0)
        form.status.data = order.status
        form.is_recurring.data = "1" if order.is_recurring else "0"
        form.is_scheduled.data = "1" if order.is_scheduled else "0"

    if form.validate_on_submit():
        order.location_id = form.location_id.data
        order.asset_id = form.asset_id.data or None
        order.assigned_to_id = form.assigned_to_id.data if form.assigned_to_id.data and form.assigned_to_id.data > 0 else None
        order.responsible_type = responsible_type_from_form(form)
        order.supplier_id = form.supplier_id.data or None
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
    return render_template("maintenance/detail.html", order=order, comment_form=comment_form, status_form=status_form)


@maintenance_bp.route("/kanban")
@login_required
def kanban():
    return render_maintenance_board("kanban")
