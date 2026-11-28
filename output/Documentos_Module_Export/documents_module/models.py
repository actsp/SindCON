from __future__ import annotations

from datetime import datetime


def make_managed_document_model(db):
    """Cria o model SQLAlchemy do modulo sem acoplar ao app principal."""

    class ManagedDocument(db.Model):
        __tablename__ = "managed_documents"
        __table_args__ = {"extend_existing": True}

        id = db.Column(db.Integer, primary_key=True)
        condominium_id = db.Column(db.Integer, nullable=True, index=True)
        traceability_id = db.Column(db.String(80), nullable=False, unique=True, index=True)
        filename = db.Column(db.String(255), nullable=False, index=True)
        original_name = db.Column(db.String(255))
        original_path = db.Column(db.Text)
        stored_path = db.Column(db.Text, nullable=False)
        thumbnail_path = db.Column(db.Text)
        extension = db.Column(db.String(20), nullable=False, index=True)
        document_type = db.Column(db.String(40), default="documento", nullable=False, index=True)
        mime_type = db.Column(db.String(120), nullable=False)
        sha256 = db.Column(db.String(64), nullable=False, index=True)
        size_bytes = db.Column(db.Integer, nullable=False, default=0)
        page_count = db.Column(db.Integer)
        title = db.Column(db.String(255), nullable=False, index=True)
        description = db.Column(db.Text)
        storage_location = db.Column(db.String(255), index=True)
        tags = db.Column(db.String(600), index=True)
        indexed_at = db.Column(db.DateTime)
        last_viewed_at = db.Column(db.DateTime)
        uploaded_by_id = db.Column(db.Integer, nullable=True, index=True)
        created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
        updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

        @property
        def display_name(self):
            return self.title or self.filename

        @property
        def size_label(self):
            value = float(self.size_bytes or 0)
            for unit in ("B", "KB", "MB", "GB"):
                if value < 1024 or unit == "GB":
                    return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
                value /= 1024
            return f"{value:.1f} GB"

    return ManagedDocument
