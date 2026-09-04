from pathlib import Path

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import ManagedDocument
from ..timezone import local_now
from .service import (
    build_tag_index,
    delete_document,
    existing_file_path,
    reindex_document,
    save_upload,
    scan_directory,
    search_documents,
    update_document_metadata,
)

documents_bp = Blueprint("documents", __name__, template_folder="../templates")


def get_document_or_404(document_id):
    document = db.session.get(ManagedDocument, document_id)
    if not document or document.condominium_id != current_user.condominium_id:
        abort(404)
    return document


def document_payload(document):
    return {
        "id": document.id,
        "traceability_id": document.traceability_id,
        "filename": document.filename,
        "title": document.title,
        "description": document.description,
        "storage_location": document.storage_location,
        "tags": document.tags,
        "document_type": document.document_type,
        "mime_type": document.mime_type,
        "sha256": document.sha256,
        "size_label": document.size_label,
        "page_count": document.page_count,
        "created_at": document.created_at.isoformat() if document.created_at else None,
        "indexed_at": document.indexed_at.isoformat() if document.indexed_at else None,
        "links": {
            "detail": url_for("documents.detail", document_id=document.id),
            "view": url_for("documents.view_file", document_id=document.id),
            "download": url_for("documents.download_file", document_id=document.id),
        },
    }


@documents_bp.get("/")
@login_required
def index():
    query = request.args.get("q", "").strip()
    document_type = request.args.get("tipo", "").strip()
    tag = request.args.get("tag", "").strip()
    rows = search_documents(current_user.condominium_id, query, document_type, tag).all()
    tag_index = build_tag_index(current_user.condominium_id)
    return render_template(
        "documents/index.html",
        rows=rows,
        query=query,
        document_type=document_type,
        tag=tag,
        tag_index=tag_index,
    )


@documents_bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "POST":
        uploads = request.files.getlist("files")
        metadata = {
            "traceability_id": request.form.get("traceability_id"),
            "title": request.form.get("title"),
            "description": request.form.get("description"),
            "storage_location": request.form.get("storage_location"),
            "tags": request.form.get("tags"),
        }
        saved = 0
        for upload_file in uploads:
            if not upload_file or not upload_file.filename:
                continue
            try:
                save_upload(upload_file, current_user.condominium_id, current_user.id, metadata)
                saved += 1
            except ValueError as exc:
                flash(str(exc), "danger")
        flash(f"{saved} documento(s) processado(s).", "success")
        return redirect(url_for("documents.index"))
    return render_template("documents/upload.html")


@documents_bp.route("/scan", methods=["GET", "POST"])
@login_required
def scan():
    if request.method == "POST":
        directory = Path(request.form.get("directory", "")).expanduser()
        try:
            imported, errors = scan_directory(directory, current_user.condominium_id, current_user.id)
            flash(f"Indexacao concluida. {imported} novo(s) documento(s) importado(s).", "success")
            for error in errors[:5]:
                flash(error, "warning")
            if len(errors) > 5:
                flash(f"Mais {len(errors) - 5} erro(s) foram omitidos.", "warning")
        except ValueError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("documents.index"))
    return render_template("documents/scan.html")


@documents_bp.get("/tags")
@login_required
def tags():
    tag_index = build_tag_index(current_user.condominium_id)
    return render_template("documents/tags.html", tag_index=tag_index)


@documents_bp.get("/<int:document_id>")
@login_required
def detail(document_id):
    document = get_document_or_404(document_id)
    return render_template("documents/detail.html", document=document)


@documents_bp.post("/<int:document_id>")
@login_required
def update(document_id):
    document = get_document_or_404(document_id)
    try:
        update_document_metadata(document, request.form)
        flash("Documento atualizado.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("documents.detail", document_id=document.id))


@documents_bp.post("/<int:document_id>/reindex")
@login_required
def reindex(document_id):
    document = get_document_or_404(document_id)
    try:
        reindex_document(document)
        flash("Documento reindexado.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("documents.detail", document_id=document.id))


@documents_bp.post("/<int:document_id>/delete")
@login_required
def delete(document_id):
    document = get_document_or_404(document_id)
    delete_document(document)
    flash("Documento removido.", "success")
    return redirect(url_for("documents.index"))


@documents_bp.get("/<int:document_id>/view")
@login_required
def view_file(document_id):
    document = get_document_or_404(document_id)
    path = existing_file_path(document.stored_path)
    if not path:
        abort(404)
    document.last_viewed_at = local_now()
    db.session.commit()
    return send_file(path, mimetype=document.mime_type, as_attachment=False, download_name=document.filename)


@documents_bp.get("/<int:document_id>/download")
@login_required
def download_file(document_id):
    document = get_document_or_404(document_id)
    path = existing_file_path(document.stored_path)
    if not path:
        abort(404)
    return send_file(path, as_attachment=True, download_name=document.filename)


@documents_bp.get("/api")
@login_required
def api_index():
    query = request.args.get("q", "").strip()
    document_type = request.args.get("tipo", "").strip()
    tag = request.args.get("tag", "").strip()
    documents = search_documents(current_user.condominium_id, query, document_type, tag).limit(200).all()
    return jsonify({"ok": True, "count": len(documents), "documents": [document_payload(item) for item in documents]})


@documents_bp.get("/api/tags")
@login_required
def api_tags():
    tag_index = build_tag_index(current_user.condominium_id)
    return jsonify(
        {
            "ok": True,
            "count": len(tag_index),
            "tags": [
                {"tag": item["tag"], "file_count": item["file_count"], "weight": item["weight"]}
                for item in tag_index
            ],
        }
    )
