from __future__ import annotations

from datetime import datetime


def make_purchase_item_model(db):
    class PurchaseItem(db.Model):
        __tablename__ = "purchase_items"
        __table_args__ = {"extend_existing": True}

        id = db.Column(db.Integer, primary_key=True)
        condominium_id = db.Column(db.Integer, nullable=True, index=True)
        title = db.Column(db.String(180), nullable=False, index=True)
        description = db.Column(db.Text)
        priority = db.Column(db.String(30), default="media", nullable=False)
        status = db.Column(db.String(40), default="aberta", nullable=False, index=True)
        previous_status = db.Column(db.String(40))
        category = db.Column(db.String(100))
        due_date = db.Column(db.Date)
        estimated_value = db.Column(db.Numeric(12, 2))
        selected_fund = db.Column(db.String(160), index=True)
        kanban_position = db.Column(db.Integer, default=0, nullable=False)
        created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
        updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    return PurchaseItem
