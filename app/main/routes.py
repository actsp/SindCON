from datetime import date, timedelta
from flask import Blueprint, render_template
from flask_login import login_required, current_user
from sqlalchemy import func, or_
from ..extensions import db
from ..models import WorkOrder, PreventivePlan
from ..analytics import dashboard_chart_data
from ..maintenance.metrics import maintenance_metrics
from ..maintenance.prioritization import maintenance_due_date

main_bp = Blueprint("main", __name__)

@main_bp.route("/")
@login_required
def dashboard():
    cid = current_user.condominium_id
    totals = dict(db.session.execute(
        db.select(WorkOrder.status, func.count(WorkOrder.id))
        .where(WorkOrder.condominium_id == cid)
        .group_by(WorkOrder.status)
    ).all())
    recent = db.session.scalars(
        db.select(WorkOrder)
        .where(WorkOrder.condominium_id == cid)
        .order_by(WorkOrder.created_at.desc()).limit(8)
    ).all()
    all_orders = db.session.scalars(
        db.select(WorkOrder).where(WorkOrder.condominium_id == cid)
    ).all()
    cutoff = date.today() + timedelta(days=30)
    preventive_due = db.session.scalars(
        db.select(PreventivePlan)
        .where(PreventivePlan.condominium_id == cid,
               PreventivePlan.next_execution <= cutoff)
        .order_by(PreventivePlan.next_execution)
    ).all()
    scheduled_orders = db.session.scalars(
        db.select(WorkOrder)
        .where(
            WorkOrder.condominium_id == cid,
            WorkOrder.status.not_in(("concluida", "cancelada")),
            or_(
                WorkOrder.next_maintenance_date.between(date.today(), cutoff),
                WorkOrder.scheduled_date.between(date.today(), cutoff),
                WorkOrder.due_date.between(date.today(), cutoff),
            ),
        )
        .order_by(WorkOrder.next_maintenance_date, WorkOrder.scheduled_date, WorkOrder.due_date)
    ).all()
    due = [
        {"title": plan.title, "next_execution": plan.next_execution, "order_id": None}
        for plan in preventive_due
    ]
    due.extend(
        {
            "title": order.title,
            "next_execution": maintenance_due_date(order),
            "order_id": order.id,
        }
        for order in scheduled_orders
    )
    due.sort(key=lambda item: item["next_execution"])
    urgent_count = len([item for item in recent if item.priority in {"urgente", "critica"}])
    return render_template("dashboard.html", totals=totals, recent=recent, due=due, charts=dashboard_chart_data(cid), urgent_count=urgent_count, maintenance_metrics=maintenance_metrics(all_orders))
