from datetime import date, timedelta
from flask import Blueprint, render_template
from flask_login import login_required, current_user
from sqlalchemy import func
from ..extensions import db
from ..models import WorkOrder, PreventivePlan
from ..analytics import dashboard_chart_data
from ..maintenance.metrics import maintenance_metrics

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
    due = db.session.scalars(
        db.select(PreventivePlan)
        .where(PreventivePlan.condominium_id == cid,
               PreventivePlan.next_execution <= date.today() + timedelta(days=30))
        .order_by(PreventivePlan.next_execution)
    ).all()
    urgent_count = len([item for item in recent if item.priority in {"urgente", "critica"}])
    return render_template("dashboard.html", totals=totals, recent=recent, due=due, charts=dashboard_chart_data(cid), urgent_count=urgent_count, maintenance_metrics=maintenance_metrics(all_orders))
