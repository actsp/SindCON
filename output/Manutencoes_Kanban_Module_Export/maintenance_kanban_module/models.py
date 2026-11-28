from __future__ import annotations

from datetime import datetime


def make_maintenance_models(db):
    """Cria os models do modulo sem depender dos models do projeto hospedeiro."""

    class WorkOrder(db.Model):
        __tablename__ = "work_orders"
        __table_args__ = {"extend_existing": True}

        id = db.Column(db.Integer, primary_key=True)
        condominium_id = db.Column(db.Integer, nullable=True, index=True)
        title = db.Column(db.String(180), nullable=False, index=True)
        description = db.Column(db.Text, nullable=False, default="")
        category = db.Column(db.String(80), default="corretiva", nullable=False)
        service_type = db.Column(db.String(80), default="manutencao", nullable=False)
        location_name = db.Column(db.String(160))
        asset_name = db.Column(db.String(160))
        responsible_name = db.Column(db.String(160))
        supplier_name = db.Column(db.String(160))
        priority = db.Column(db.String(20), default="media", nullable=False, index=True)
        status = db.Column(db.String(40), default="aberta", nullable=False, index=True)
        kanban_column_id = db.Column(db.String(40), default="aberta", nullable=False, index=True)
        kanban_position = db.Column(db.Integer, default=0, nullable=False)
        version = db.Column(db.Integer, default=1, nullable=False)
        scheduled_date = db.Column(db.Date)
        due_date = db.Column(db.Date)
        estimated_cost = db.Column(db.Numeric(12, 2))
        cover_image = db.Column(db.String(255))
        started_at = db.Column(db.DateTime)
        completed_at = db.Column(db.DateTime)
        created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
        updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)

    class MaintenanceMovement(db.Model):
        __tablename__ = "maintenance_movements"
        __table_args__ = {"extend_existing": True}

        id = db.Column(db.Integer, primary_key=True)
        maintenance_id = db.Column(db.Integer, db.ForeignKey("work_orders.id"), nullable=False, index=True)
        condominium_id = db.Column(db.Integer, nullable=True, index=True)
        user_id = db.Column(db.Integer, nullable=True, index=True)
        from_status = db.Column(db.String(40))
        to_status = db.Column(db.String(40), nullable=False)
        from_column_id = db.Column(db.String(40))
        to_column_id = db.Column(db.String(40), nullable=False)
        from_position = db.Column(db.Integer, default=0)
        to_position = db.Column(db.Integer, default=0)
        version = db.Column(db.Integer, nullable=False)
        source = db.Column(db.String(40), default="kanban", nullable=False)
        note = db.Column(db.Text)
        created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    return WorkOrder, MaintenanceMovement
