"""Modulo Documentos exportavel.

Use `create_documents_blueprint` para registrar o organizador de documentos
em outro projeto Flask.
"""

from .models import make_managed_document_model
from .routes import create_documents_blueprint

__all__ = ["create_documents_blueprint", "make_managed_document_model"]
