from __future__ import annotations

from datetime import datetime


def make_agenda_event_model(db):
    class AgendaEvent(db.Model):
        __tablename__ = "agenda_events"
        __table_args__ = {"extend_existing": True}

        id = db.Column(db.Integer, primary_key=True)
        condominium_id = db.Column(db.Integer, nullable=True, index=True)
        title = db.Column(db.String(160), nullable=False)
        event_type = db.Column(db.String(40), default="geral", nullable=False, index=True)
        start_at = db.Column(db.DateTime, nullable=False, index=True)
        end_at = db.Column(db.DateTime)
        location = db.Column(db.String(180))
        description = db.Column(db.Text)
        created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
        updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    return AgendaEvent
