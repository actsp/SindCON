from __future__ import annotations

import hashlib
import mimetypes
import re
import shutil
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from flask import current_app
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import or_
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

ALLOWED_DOCUMENT_EXTENSIONS = {
    "pdf",
    "png",
    "jpg",
    "jpeg",
    "webp",
    "bmp",
    "tif",
    "tiff",
    "txt",
    "csv",
    "doc",
    "docx",
    "xls",
    "xlsx",
}
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"}


def local_now():
    return datetime.now()


def documents_storage_root():
    root = Path(current_app.config.get("DOCUMENTS_STORAGE_FOLDER", "instance/documentos"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def documents_thumbnail_root():
    root = Path(current_app.config.get("DOCUMENTS_THUMBNAIL_FOLDER", "instance/documentos_thumbs"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def allowed_file(filename):
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return extension in ALLOWED_DOCUMENT_EXTENSIONS


def parse_tags(tags):
    if not tags:
        return []
    parsed = []
    seen = set()
    for raw_tag in re.split(r"[,;\n]+", tags):
        tag = " ".join(raw_tag.strip().split())
        key = tag.casefold()
        if tag and key not in seen:
            parsed.append(tag)
            seen.add(key)
    return parsed


def normalize_tags(tags):
    return ", ".join(parse_tags(tags)) or None


def calculate_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file_obj:
        for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def classify_document(extension):
    if extension == "pdf":
        return "pdf"
    if extension in IMAGE_EXTENSIONS:
        return "imagem"
    return "documento"


def generate_traceability_id(db, ManagedDocument, condominium_id):
    cid = int(condominium_id or 1)
    prefix = f"DOC-{datetime.now().strftime('%Y%m%d')}-{cid:04d}"
    existing = (
        db.session.query(ManagedDocument.traceability_id)
        .filter(ManagedDocument.traceability_id.like(f"{prefix}-%"))
        .all()
    )
    indexes = []
    for (traceability_id,) in existing:
        suffix = str(traceability_id).rsplit("-", 1)[-1]
        if suffix.isdigit():
            indexes.append(int(suffix))
    return f"{prefix}-{(max(indexes) if indexes else 0) + 1:04d}"


def normalize_traceability_id(value):
    return " ".join(str(value or "").strip().split())


def ensure_unique_traceability_id(db, ManagedDocument, traceability_id, document_id=None):
    if not traceability_id:
        raise ValueError("Informe um ID valido para o documento.")
    query = db.session.query(ManagedDocument).filter_by(traceability_id=traceability_id)
    if document_id:
        query = query.filter(ManagedDocument.id != document_id)
    if query.first():
        raise ValueError("Este ID de documento ja esta em uso.")


def get_page_count(path, extension):
    if extension != "pdf":
        return None
    try:
        return len(PdfReader(str(path)).pages)
    except (OSError, PdfReadError, ValueError):
        return None


def create_image_thumbnail(source_path, document_key):
    thumbnail_path = documents_thumbnail_root() / f"{document_key}.jpg"
    try:
        with Image.open(source_path) as image:
            image.thumbnail((420, 420))
            image.convert("RGB").save(thumbnail_path, "JPEG", quality=85)
        return str(thumbnail_path)
    except (UnidentifiedImageError, OSError):
        return None


def create_placeholder_thumbnail(document_key):
    thumbnail_path = documents_thumbnail_root() / f"{document_key}.jpg"
    image = Image.new("RGB", (420, 420), color=(248, 250, 252))
    image.save(thumbnail_path, "JPEG", quality=85)
    return str(thumbnail_path)


def remove_file(path_value):
    if not path_value:
        return
    try:
        Path(path_value).unlink(missing_ok=True)
    except OSError:
        current_app.logger.warning("Nao foi possivel remover documento gerenciado: %s", path_value)


def existing_file_path(path_value):
    if not path_value:
        return None
    path = Path(path_value)
    if path.exists() and path.is_file():
        return path.resolve()
    return None


def persist_document(db, ManagedDocument, source_path, original_filename, condominium_id, user_id=None, metadata=None, original_path=None):
    metadata = metadata or {}
    if not original_filename or not allowed_file(original_filename):
        raise ValueError("Envie PDF, imagem, texto, planilha ou documento Office.")

    extension = original_filename.rsplit(".", 1)[-1].lower()
    sha256 = calculate_sha256(source_path)
    existing = (
        db.session.query(ManagedDocument)
        .filter_by(condominium_id=condominium_id, sha256=sha256)
        .first()
    )
    if existing:
        return existing

    safe_name = secure_filename(original_filename) or f"documento.{extension}"
    stored_name = f"{uuid4().hex}_{safe_name}"
    stored_path = documents_storage_root() / stored_name
    shutil.copy2(source_path, stored_path)

    document_key = stored_path.stem
    document_type = classify_document(extension)
    thumbnail_path = (
        create_image_thumbnail(stored_path, document_key)
        if document_type == "imagem"
        else create_placeholder_thumbnail(document_key)
    )
    title = (metadata.get("title") or Path(original_filename).stem).strip()
    traceability_id = normalize_traceability_id(metadata.get("traceability_id")) or generate_traceability_id(db, ManagedDocument, condominium_id)
    ensure_unique_traceability_id(db, ManagedDocument, traceability_id)
    document = ManagedDocument(
        condominium_id=condominium_id,
        traceability_id=traceability_id,
        filename=safe_name,
        original_name=original_filename,
        original_path=original_path,
        stored_path=str(stored_path),
        thumbnail_path=thumbnail_path,
        extension=extension,
        document_type=document_type,
        mime_type=mimetypes.guess_type(original_filename)[0] or "application/octet-stream",
        sha256=sha256,
        size_bytes=stored_path.stat().st_size,
        page_count=get_page_count(stored_path, extension),
        title=title or safe_name,
        description=(metadata.get("description") or "").strip() or None,
        storage_location=(metadata.get("storage_location") or "").strip() or None,
        tags=normalize_tags(metadata.get("tags")),
        indexed_at=local_now(),
        uploaded_by_id=user_id,
    )
    db.session.add(document)
    db.session.commit()
    return document


def save_upload(db, ManagedDocument, upload, condominium_id, user_id=None, metadata=None):
    if not isinstance(upload, FileStorage) or not upload.filename:
        raise ValueError("Arquivo nao informado.")
    if not allowed_file(upload.filename):
        raise ValueError("Formato nao permitido para documentos.")
    temp_path = documents_storage_root() / f"tmp_{uuid4().hex}_{secure_filename(upload.filename)}"
    upload.save(temp_path)
    try:
        return persist_document(db, ManagedDocument, temp_path, upload.filename, condominium_id, user_id, metadata)
    finally:
        temp_path.unlink(missing_ok=True)


def scan_directory(db, ManagedDocument, directory, condominium_id, user_id=None):
    directory = Path(directory).expanduser()
    if not directory.exists() or not directory.is_dir():
        raise ValueError("Informe uma pasta local valida.")
    imported = 0
    errors = []
    for path in directory.rglob("*"):
        if not path.is_file() or not allowed_file(path.name):
            continue
        try:
            before = db.session.query(ManagedDocument.id).filter_by(condominium_id=condominium_id, sha256=calculate_sha256(path)).scalar()
            document = persist_document(db, ManagedDocument, path, path.name, condominium_id, user_id, original_path=str(path))
            if before != document.id:
                imported += 1
        except (OSError, ValueError) as exc:
            errors.append(f"{path}: {exc}")
    return imported, errors


def search_documents(db, ManagedDocument, condominium_id, query=None, document_type=None, tag=None):
    statement = db.session.query(ManagedDocument).filter_by(condominium_id=condominium_id)
    if query:
        like = f"%{query.strip()}%"
        statement = statement.filter(
            or_(
                ManagedDocument.filename.ilike(like),
                ManagedDocument.original_name.ilike(like),
                ManagedDocument.traceability_id.ilike(like),
                ManagedDocument.title.ilike(like),
                ManagedDocument.description.ilike(like),
                ManagedDocument.storage_location.ilike(like),
                ManagedDocument.tags.ilike(like),
                ManagedDocument.sha256.ilike(like),
            )
        )
    if document_type in {"pdf", "imagem", "documento"}:
        statement = statement.filter_by(document_type=document_type)
    if tag:
        statement = statement.filter(ManagedDocument.tags.ilike(f"%{tag.strip()}%"))
    return statement.order_by(ManagedDocument.updated_at.desc(), ManagedDocument.id.desc())


def update_document_metadata(db, ManagedDocument, document, payload):
    filename = (payload.get("filename") or document.filename).strip()
    if not allowed_file(filename):
        raise ValueError("O nome precisa manter uma extensao permitida.")
    traceability_id = normalize_traceability_id(payload.get("traceability_id") or document.traceability_id)
    ensure_unique_traceability_id(db, ManagedDocument, traceability_id, document.id)
    document.traceability_id = traceability_id
    document.filename = secure_filename(filename) or filename
    document.extension = filename.rsplit(".", 1)[-1].lower()
    document.document_type = classify_document(document.extension)
    document.mime_type = mimetypes.guess_type(filename)[0] or document.mime_type
    document.title = (payload.get("title") or document.title).strip()
    document.description = (payload.get("description") or "").strip() or None
    document.storage_location = (payload.get("storage_location") or "").strip() or None
    document.tags = normalize_tags(payload.get("tags"))
    document.indexed_at = local_now()
    db.session.commit()
    return document


def reindex_document(db, document):
    source_path = existing_file_path(document.original_path) or existing_file_path(document.stored_path)
    if not source_path:
        raise ValueError("Arquivo original/armazenado nao encontrado.")
    document.sha256 = calculate_sha256(source_path)
    document.size_bytes = source_path.stat().st_size
    document.page_count = get_page_count(source_path, document.extension)
    document.indexed_at = local_now()
    db.session.commit()
    return document


def delete_document(db, document, remove_files=True):
    if remove_files:
        remove_file(document.thumbnail_path)
        remove_file(document.stored_path)
    db.session.delete(document)
    db.session.commit()


def normalize_weight(count, min_count, max_count):
    if max_count <= min_count:
        return 10
    normalized = 1 + round(((count - min_count) / (max_count - min_count)) * 9)
    return max(1, min(10, normalized))


def build_tag_index(db, ManagedDocument, condominium_id):
    documents = db.session.query(ManagedDocument).filter_by(condominium_id=condominium_id).all()
    tags = {}
    for document in documents:
        for tag in parse_tags(document.tags):
            key = tag.casefold()
            tags.setdefault(key, {"tag": tag, "documents": []})["documents"].append(document)
    if not tags:
        return []
    counts = [len(item["documents"]) for item in tags.values()]
    min_count = min(counts)
    max_count = max(counts)
    index = []
    for item in tags.values():
        file_count = len(item["documents"])
        index.append(
            {
                "tag": item["tag"],
                "file_count": file_count,
                "weight": normalize_weight(file_count, min_count, max_count),
                "documents": item["documents"],
            }
        )
    return sorted(index, key=lambda item: (-item["file_count"], item["tag"].casefold()))
