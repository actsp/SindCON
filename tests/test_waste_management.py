from datetime import datetime
from decimal import Decimal

from pypdf import PdfReader

from app.extensions import db
from app.models import Condominium, WasteCircularTransfer, WasteRecord


def test_waste_management_page_lists_condominiums(auth):
    response = auth.get("/gestao-residuos/")

    assert response.status_code == 200
    assert b"Gest" in response.data
    assert b"Descri" in response.data
    assert b"Condom" in response.data
    assert b"Teste" in response.data


def test_waste_record_crud(auth, app):
    with app.app_context():
        condominium = Condominium(name="Residencial Extra", active=True)
        db.session.add(condominium)
        db.session.commit()
        condominium_id = condominium.id

    response = auth.post(
        "/gestao-residuos/",
        data={
            "description": "Reciclaveis",
            "quantity": "12,50",
            "purpose_origin": "Coleta seletiva",
            "condominium_id": str(condominium_id),
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Reciclaveis" in response.data
    assert b"Residencial Extra" in response.data
    with app.app_context():
        record = db.session.query(WasteRecord).one()
        assert record.description == "Reciclaveis"
        assert record.quantity == Decimal("12.50")
        assert record.purpose_origin == "Coleta seletiva"
        assert record.condominium_id == condominium_id
        record_id = record.id

    response = auth.post(
        f"/gestao-residuos/{record_id}/editar",
        data={
            "description": "Organicos",
            "quantity": "8.25",
            "purpose_origin": "Jardinagem",
            "condominium_id": "1",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Organicos" in response.data
    with app.app_context():
        record = db.session.get(WasteRecord, record_id)
        assert record.description == "Organicos"
        assert record.quantity == Decimal("8.25")
        assert record.condominium_id == 1

    response = auth.post(f"/gestao-residuos/{record_id}/excluir", follow_redirects=True)

    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(WasteRecord, record_id) is None


def test_waste_management_filters_records_by_selected_condominium(auth, app):
    with app.app_context():
        extra = Condominium(name="Residencial Filtro", active=True)
        db.session.add(extra)
        db.session.flush()
        db.session.add_all([
            WasteRecord(
                condominium_id=1,
                description="Residuo Teste",
                quantity=Decimal("5.00"),
                purpose_origin="Origem Teste",
            ),
            WasteRecord(
                condominium_id=extra.id,
                description="Residuo Extra",
                quantity=Decimal("9.00"),
                purpose_origin="Origem Extra",
            ),
        ])
        db.session.commit()
        extra_id = extra.id

    response = auth.get(f"/gestao-residuos/?condominium_id={extra_id}")

    assert response.status_code == 200
    assert b"Filtrar por condom" in response.data
    assert b"Residuo Extra" in response.data
    assert b"9,00" in response.data
    assert b"Origem Extra" in response.data
    assert b"Residuo Teste" not in response.data
    assert f"/gestao-residuos/relatorio.pdf?condominium_id={extra_id}".encode() in response.data


def test_waste_management_pdf_report_is_filtered(auth, app, tmp_path):
    with app.app_context():
        extra = Condominium(name="Residencial PDF", active=True)
        db.session.add(extra)
        db.session.flush()
        db.session.add_all([
            WasteRecord(
                condominium_id=1,
                description="Nao entra no PDF",
                quantity=Decimal("1.00"),
                purpose_origin="Outro condominio",
            ),
            WasteRecord(
                condominium_id=extra.id,
                description="Reciclaveis PDF",
                quantity=Decimal("12.50"),
                purpose_origin="Coleta seletiva",
            ),
        ])
        db.session.commit()
        extra_id = extra.id

    response = auth.get(f"/gestao-residuos/relatorio.pdf?condominium_id={extra_id}")

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert "attachment" not in (response.headers.get("Content-Disposition") or "")

    pdf_path = tmp_path / "residuos.pdf"
    pdf_path.write_bytes(response.data)
    reader = PdfReader(str(pdf_path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    total_pages = len(reader.pages)
    assert all(f"{page_number}/{total_pages}" in (page.extract_text() or "") for page_number, page in enumerate(reader.pages, 1))
    assert "Gest" in text
    assert "Res" in text
    assert "Relatorio de Gestao de Residuos" not in text
    assert "Residencial PDF" in text
    assert "Reciclaveis PDF" in text
    assert "12,50" in text
    assert "Nao entra no PDF" not in text


def test_waste_management_pdf_report_respects_date_range(auth, app, tmp_path):
    with app.app_context():
        old = WasteRecord(
            condominium_id=1,
            description="Residuo Antigo",
            quantity=Decimal("1.00"),
            purpose_origin="Fora do periodo",
        )
        inside = WasteRecord(
            condominium_id=1,
            description="Residuo No Periodo",
            quantity=Decimal("2.00"),
            purpose_origin="Dentro do periodo",
        )
        db.session.add_all([old, inside])
        db.session.flush()
        old.created_at = old.updated_at = datetime(2026, 7, 15, 10, 0)
        inside.created_at = inside.updated_at = datetime(2026, 8, 15, 10, 0)
        db.session.commit()

    response = auth.get("/gestao-residuos/relatorio.pdf?condominium_id=1&date_from=2026-08-01&date_to=2026-08-31")

    assert response.status_code == 200
    pdf_path = tmp_path / "residuos-periodo.pdf"
    pdf_path.write_bytes(response.data)
    reader = PdfReader(str(pdf_path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Residuo No Periodo" in text
    assert "Residuo Antigo" not in text


def test_waste_circular_transfer_debits_source_and_can_be_cancelled(auth, app):
    with app.app_context():
        destination = Condominium(name="Residencial Destino", active=True)
        record = WasteRecord(
            condominium_id=1,
            description="Madeira",
            quantity=Decimal("10.00"),
            purpose_origin="Obra",
        )
        db.session.add_all([destination, record])
        db.session.commit()
        record_id = record.id
        destination_id = destination.id

    response = auth.post(
        "/gestao-residuos/repasse-circular",
        data={
            "source_record_id": str(record_id),
            "transfer_quantity": "3,50",
            "purpose_destination": "Reuso",
            "destination_condominium_id": str(destination_id),
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"REPASSE CIRCULAR" in response.data
    assert b"Madeira" in response.data
    assert b"6,50" in response.data
    with app.app_context():
        record = db.session.get(WasteRecord, record_id)
        transfer = db.session.query(WasteCircularTransfer).one()
        assert record.quantity == Decimal("6.50")
        assert record.history.startswith("Repasse Circular confirmado")
        assert transfer.quantity == Decimal("3.50")
        assert transfer.status == "confirmado"
        assert transfer.history.startswith("Repasse Circular confirmado")
        transfer_id = transfer.id

    response = auth.post(
        f"/gestao-residuos/repasse-circular/{transfer_id}/cancelar",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"cancelado" in response.data
    with app.app_context():
        record = db.session.get(WasteRecord, record_id)
        transfer = db.session.get(WasteCircularTransfer, transfer_id)
        assert record.quantity == Decimal("10.00")
        assert transfer.status == "cancelado"
        assert record.history.startswith("Repasse Circular cancelado")
        assert "QTD devolvida ao saldo de origem" in record.history
        assert transfer.history.startswith("Repasse Circular cancelado")
        assert "QTD devolvida ao saldo de origem" in transfer.history


def test_waste_circular_transfer_rejects_quantity_above_available(auth, app):
    with app.app_context():
        destination = Condominium(name="Residencial Sem Saldo", active=True)
        record = WasteRecord(
            condominium_id=1,
            description="Metal",
            quantity=Decimal("2.00"),
            purpose_origin="Coleta",
        )
        db.session.add_all([destination, record])
        db.session.commit()
        record_id = record.id
        destination_id = destination.id

    response = auth.post(
        "/gestao-residuos/repasse-circular",
        data={
            "source_record_id": str(record_id),
            "transfer_quantity": "3,00",
            "purpose_destination": "Reuso",
            "destination_condominium_id": str(destination_id),
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"maior que o saldo disponivel" in response.data
    with app.app_context():
        record = db.session.get(WasteRecord, record_id)
        assert record.quantity == Decimal("2.00")
        assert db.session.query(WasteCircularTransfer).count() == 0
