from io import BytesIO
from pathlib import Path

from PIL import Image

from app.documents.service import build_tag_index, parse_tags
from app.extensions import db
from app.models import ManagedDocument


def make_png(color=(15, 118, 110)):
    image = Image.new("RGB", (32, 32), color=color)
    buffer = BytesIO()
    image.save(buffer, "PNG")
    buffer.seek(0)
    return buffer


def configure_document_paths(app, tmp_path):
    app.config["DOCUMENTS_STORAGE_FOLDER"] = str(tmp_path / "documentos")
    app.config["DOCUMENTS_THUMBNAIL_FOLDER"] = str(tmp_path / "thumbs")


def test_documents_upload_creates_indexed_document(auth, app, tmp_path):
    configure_document_paths(app, tmp_path)
    response = auth.post(
        "/documentos/upload",
        data={
            "files": [(make_png(), "ata.png")],
            "traceability_id": "ATA-2026-001",
            "title": "Ata Assembleia",
            "description": "Ata digitalizada",
            "storage_location": "Armario A / Pasta Atas",
            "tags": "ata, assembleia, 2026",
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Ata Assembleia" in response.data
    assert b"ATA-2026-001" in response.data
    with app.app_context():
        document = db.session.query(ManagedDocument).one()
        assert document.traceability_id == "ATA-2026-001"
        assert document.storage_location == "Armario A / Pasta Atas"
        assert document.tags == "ata, assembleia, 2026"
        assert Path(document.stored_path).exists()
        assert Path(document.thumbnail_path).exists()


def test_documents_page_and_aliases_are_active(auth):
    response = auth.get("/documentos/")
    assert response.status_code == 200
    assert b"Documentos" in response.data
    assert b"Digitalizar/Enviar" in response.data

    for path in ("/documentos", "/documentacao"):
        response = auth.get(path, follow_redirects=True)
        assert response.status_code == 200
        assert b"Documentos" in response.data


def test_documents_api_search_returns_document(auth, app, tmp_path):
    configure_document_paths(app, tmp_path)
    auth.post(
        "/documentos/upload",
        data={"files": [(make_png(), "contrato.png")], "tags": "contrato, manutencao"},
        content_type="multipart/form-data",
    )
    response = auth.get("/documentos/api?q=contrato")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["count"] == 1
    assert payload["documents"][0]["filename"] == "contrato.png"


def test_documents_duplicate_upload_is_deduplicated(auth, app, tmp_path):
    configure_document_paths(app, tmp_path)
    png_bytes = make_png().getvalue()
    for _ in range(2):
        auth.post(
            "/documentos/upload",
            data={"files": [(BytesIO(png_bytes), "repetido.png")]},
            content_type="multipart/form-data",
        )
    with app.app_context():
        assert db.session.query(ManagedDocument).count() == 1


def test_documents_tags_are_weighted_for_seo(auth, app, tmp_path):
    configure_document_paths(app, tmp_path)
    auth.post(
        "/documentos/upload",
        data={"files": [(make_png(), "a.png")], "tags": "Fiscal, Contrato"},
        content_type="multipart/form-data",
    )
    auth.post(
        "/documentos/upload",
        data={"files": [(make_png((255, 255, 255)), "b.png")], "tags": "Fiscal"},
        content_type="multipart/form-data",
    )
    with app.app_context():
        tag_index = build_tag_index(1)
    assert tag_index[0]["tag"] == "Fiscal"
    assert tag_index[0]["file_count"] == 2
    assert tag_index[0]["weight"] == 10


def test_documents_metadata_can_be_updated(auth, app, tmp_path):
    configure_document_paths(app, tmp_path)
    auth.post(
        "/documentos/upload",
        data={"files": [(make_png(), "antigo.png")]},
        content_type="multipart/form-data",
    )
    response = auth.post(
        "/documentos/1",
        data={
            "traceability_id": "DOC-FISCAL-2026-99",
            "filename": "novo.png",
            "title": "Novo titulo",
            "description": "Descricao atualizada",
            "storage_location": "Nuvem futura / Fiscal",
            "tags": "seo; fiscal; seo",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        document = db.session.get(ManagedDocument, 1)
        assert document.traceability_id == "DOC-FISCAL-2026-99"
        assert document.filename == "novo.png"
        assert document.title == "Novo titulo"
        assert document.storage_location == "Nuvem futura / Fiscal"
        assert document.tags == "seo, fiscal"


def test_documents_reject_duplicate_traceability_id(auth, app, tmp_path):
    configure_document_paths(app, tmp_path)
    auth.post(
        "/documentos/upload",
        data={"files": [(make_png(), "primeiro.png")], "traceability_id": "DOC-UNICO"},
        content_type="multipart/form-data",
    )
    response = auth.post(
        "/documentos/upload",
        data={"files": [(make_png((255, 255, 255)), "segundo.png")], "traceability_id": "DOC-UNICO"},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Este ID de documento ja esta em uso." in response.data
    with app.app_context():
        assert db.session.query(ManagedDocument).count() == 1


def test_parse_tags_splits_and_deduplicates_terms():
    assert parse_tags("Fiscal, contrato; Fiscal\n2026") == ["Fiscal", "contrato", "2026"]
