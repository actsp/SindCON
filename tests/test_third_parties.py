from datetime import datetime, time, timedelta
from io import BytesIO

from pypdf import PdfReader

from app.extensions import db
from app.models import FacialAccessLog, FacialGuest, Supplier, ThirdPartyCheckIn, ThirdPartyWorker
from app.security import protect_text
from app.timezone import local_now
from app.third_parties.routes import WEEKDAY_FIELDS


def create_supplier(app):
    with app.app_context():
        supplier = Supplier(
            condominium_id=1,
            name="Portaria Segura",
            specialty="Portaria",
            active=True,
        )
        db.session.add(supplier)
        db.session.commit()
        return supplier.id


def mark_worker_for_date(worker, work_date):
    setattr(worker, WEEKDAY_FIELDS[work_date.weekday()], True)


def test_third_parties_page_lists_excel_like_table_and_suppliers(auth, app):
    create_supplier(app)

    response = auth.get("/terceiros/")

    assert response.status_code == 200
    assert b"Terceiros" in response.data
    assert b"<th>ID</th>" in response.data
    assert b"Nome do Prestador" in response.data
    assert b"<th>CPF</th>" in response.data
    assert b"<th>e-mail</th>" in response.data
    assert b"F&eacute;rias" in response.data
    assert b"Emitir relat&oacute;rio PDF" in response.data
    assert b"Segunda-feira" in response.data
    assert b"Domingo" in response.data
    assert b"Portaria Segura" in response.data
    assert b"Vigilante" in response.data
    assert b"Quem" in response.data
    assert b"Prestadores trabalhando hoje" in response.data
    assert b"data-auto-refresh-ms=\"10000\"" in response.data
    assert b"Atualiza" in response.data
    assert b"Portaria facial" in response.data
    assert b"Novo cadastro facial" in response.data
    assert b"Gerenciar faciais" in response.data
    assert b"/terceiros/convidados/cadastro" in response.data
    assert b"/terceiros/convidados/cadastrar" in response.data
    assert b"https://127.0.0.1:5051" not in response.data


def test_facial_admin_has_new_registration_link_and_alias(auth):
    response = auth.get("/terceiros/faciais")

    assert response.status_code == 200
    assert b"Novo cadastro facial" in response.data
    assert b"/terceiros/convidados/cadastrar" in response.data

    response = auth.get("/terceiros/convidados/cadastrar")

    assert response.status_code == 200
    assert b"Cadastro facial de visitante/prestador" in response.data
    assert b'id="guest-start-camera"' in response.data
    assert b'id="guest-upload-button"' in response.data
    assert b"/terceiros/convidados/cadastrar" in response.data


def test_third_party_worker_crud(auth, app):
    supplier_id = create_supplier(app)

    response = auth.post(
        "/terceiros/",
        data={
            "worker_code": "TER-001",
            "provider_name": "Joao Silva",
            "cpf": "123.456.789-00",
            "email": "JOAO@EXEMPLO.COM",
            "entry_time": "08:00",
            "exit_time": "17:00",
            "service_type": "Portaria",
            "supplier_id": str(supplier_id),
            "observation": "Cobertura ferias",
            "ferias": "on",
            "works_monday": "on",
            "works_friday": "on",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"TER-001" in response.data
    assert b"Joao Silva" in response.data
    assert b"123.456.789-00" in response.data
    assert b"joao@exemplo.com" in response.data
    assert b"/terceiros/1/qrcode.png" in response.data
    assert b"http://localhost:5050/cadastro-facial?id=TER-001&amp;nome=Joao+Silva" in response.data
    assert b"email=joao%40exemplo.com" in response.data
    assert b"cpf=123.456.789-00" in response.data
    assert b"Selecionar ID do prestador" in response.data
    assert b"ID TER-001 - Joao Silva" in response.data
    with app.app_context():
        worker = db.session.query(ThirdPartyWorker).one()
        assert worker.worker_code == "TER-001"
        assert worker.provider_name == "Joao Silva"
        assert worker.cpf == "123.456.789-00"
        assert worker.email == "joao@exemplo.com"
        assert worker.entry_time.strftime("%H:%M") == "08:00"
        assert worker.exit_time.strftime("%H:%M") == "17:00"
        assert worker.service_type == "Portaria"
        assert worker.supplier_id == supplier_id
        assert worker.ferias is True
        assert worker.works_monday is True
        assert worker.works_friday is True
        assert worker.works_sunday is False
        worker_id = worker.id

    response = auth.post(
        f"/terceiros/{worker_id}/editar",
        data={
            "worker_code": "TER-002",
            "provider_name": "Joao Silva Atualizado",
            "cpf": "987.654.321-00",
            "email": "joao.atualizado@exemplo.com",
            "entry_time": "09:00",
            "exit_time": "18:00",
            "service_type": "Vigilante",
            "supplier_id": "",
            "observation": "Posto principal",
            "works_saturday": "on",
            "works_sunday": "on",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"TER-002" in response.data
    assert b"Joao Silva Atualizado" in response.data
    assert b"987.654.321-00" in response.data
    assert b"joao.atualizado@exemplo.com" in response.data
    with app.app_context():
        worker = db.session.get(ThirdPartyWorker, worker_id)
        assert worker.worker_code == "TER-002"
        assert worker.cpf == "987.654.321-00"
        assert worker.email == "joao.atualizado@exemplo.com"
        assert worker.service_type == "Vigilante"
        assert worker.supplier_id is None
        assert worker.ferias is False
        assert worker.works_monday is False
        assert worker.works_saturday is True
        assert worker.works_sunday is True

    response = auth.post(f"/terceiros/{worker_id}/excluir", follow_redirects=True)

    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(ThirdPartyWorker, worker_id) is None


def test_facial_admin_delete_removes_facial_guest_and_personal_data(auth, app):
    with app.app_context():
        guest = FacialGuest(
            condominium_id=1,
            public_id="face-delete-001",
            name="Prestador Facial",
            email="facial@example.com",
            cpf="12345678900",
            photo_protected=protect_text("data:image/jpeg;base64,ZmFrZQ=="),
            consent_accepted=True,
        )
        db.session.add(guest)
        db.session.flush()
        log = FacialAccessLog(
            condominium_id=1,
            facial_guest_id=guest.id,
            status="allowed",
            confidence=0.91,
            source="portaria",
        )
        db.session.add(log)
        db.session.commit()
        log_id = log.id

    response = auth.post("/terceiros/faciais/face-delete-001/excluir", follow_redirects=True)

    assert response.status_code == 200
    assert b"Prestador Facial" not in response.data
    assert b"face-delete-001" not in response.data
    with app.app_context():
        assert db.session.scalar(db.select(FacialGuest).where(FacialGuest.public_id == "face-delete-001")) is None
        persisted_log = db.session.get(FacialAccessLog, log_id)
        assert persisted_log is not None
        assert persisted_log.facial_guest_id is None


def test_facial_admin_delete_also_purges_previously_revoked_guest(auth, app):
    with app.app_context():
        guest = FacialGuest(
            condominium_id=1,
            public_id="face-revoked-001",
            name="Prestador Revogado",
            email="revogado@example.com",
            cpf="98765432100",
            photo_protected=protect_text("data:image/jpeg;base64,"),
            consent_accepted=True,
            active=False,
            deleted_at=local_now(),
        )
        db.session.add(guest)
        db.session.commit()

    response = auth.post("/terceiros/faciais/face-revoked-001/excluir", follow_redirects=True)

    assert response.status_code == 200
    assert b"Prestador Revogado" not in response.data
    assert b"face-revoked-001" not in response.data
    with app.app_context():
        assert db.session.scalar(db.select(FacialGuest).where(FacialGuest.public_id == "face-revoked-001")) is None


def test_third_party_worker_qrcode_download(auth, app):
    supplier_id = create_supplier(app)
    with app.app_context():
        worker = ThirdPartyWorker(
            condominium_id=1,
            worker_code="TER-QR",
            provider_name="Prestador QR",
            cpf="123.456.789-00",
            email="prestador.qr@example.com",
            service_type="Portaria",
            supplier_id=supplier_id,
        )
        db.session.add(worker)
        db.session.commit()
        worker_id = worker.id

    response = auth.get(f"/terceiros/{worker_id}/qrcode.png")

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert "attachment" in (response.headers.get("Content-Disposition") or "")
    assert f"qrcode-terceiro-{worker_id}-Prestador-QR.png" in response.headers["Content-Disposition"]


def test_third_party_worker_rejects_invalid_service(auth, app):
    response = auth.post(
        "/terceiros/",
        data={
            "provider_name": "Prestador Teste",
            "service_type": "Invalido",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Revise os dados do terceiro antes de salvar." in response.data
    with app.app_context():
        assert db.session.query(ThirdPartyWorker).count() == 0


def test_third_party_worker_rejects_duplicate_worker_code(auth, app):
    auth.post(
        "/terceiros/",
        data={
            "worker_code": "TER-UNICO",
            "provider_name": "Primeiro",
            "service_type": "Outros",
        },
    )

    response = auth.post(
        "/terceiros/",
        data={
            "worker_code": "TER-UNICO",
            "provider_name": "Segundo",
            "service_type": "Outros",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Revise os dados do terceiro antes de salvar." in response.data
    with app.app_context():
        assert db.session.query(ThirdPartyWorker).count() == 1


def test_third_party_worker_auto_generates_editable_numeric_id(auth, app):
    response = auth.post(
        "/terceiros/",
        data={
            "provider_name": "Prestador Auto",
            "service_type": "Outros",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b'name="worker_code" value="1"' in response.data
    assert b"http://localhost:5050/cadastro-facial?id=1&amp;nome=Prestador+Auto" in response.data
    with app.app_context():
        worker = db.session.query(ThirdPartyWorker).one()
        assert worker.worker_code == "1"

    response = auth.post(
        "/terceiros/",
        data={
            "provider_name": "Prestador Auto 2",
            "service_type": "Outros",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    with app.app_context():
        codes = [worker.worker_code for worker in db.session.scalars(db.select(ThirdPartyWorker).order_by(ThirdPartyWorker.id))]
        assert codes == ["1", "2"]


def test_third_parties_monitoring_dashboard_groups_workers(auth, app):
    supplier_id = create_supplier(app)
    with app.app_context():
        open_worker = ThirdPartyWorker(
            condominium_id=1,
            worker_code="TER-OPEN",
            provider_name="Larissa Oliveira",
            cpf="111.111.111-11",
            email="larissa@example.com",
            entry_time=time(9, 0),
            exit_time=time(18, 0),
            service_type="Portaria",
            supplier_id=supplier_id,
        )
        checked_out_worker = ThirdPartyWorker(
            condominium_id=1,
            worker_code="TER-OUT",
            provider_name="Jacob Jones",
            cpf="222.222.222-22",
            email="jacob@example.com",
            entry_time=time(8, 0),
            exit_time=time(17, 0),
            service_type="Vigilante",
            supplier_id=supplier_id,
        )
        absent_worker = ThirdPartyWorker(
            condominium_id=1,
            worker_code="TER-ABSENT",
            provider_name="Marcelo Ramon",
            cpf="333.333.333-33",
            email="marcelo@example.com",
            entry_time=time(8, 0),
            exit_time=time(16, 0),
            service_type="ASG",
            supplier_id=supplier_id,
            ferias=True,
        )
        db.session.add_all([open_worker, checked_out_worker, absent_worker])
        db.session.flush()

        now = local_now().replace(hour=9, minute=1, second=0, microsecond=0)
        mark_worker_for_date(open_worker, now.date())
        mark_worker_for_date(checked_out_worker, now.date())
        mark_worker_for_date(absent_worker, now.date())
        db.session.flush()
        db.session.add(
            ThirdPartyCheckIn(
                condominium_id=1,
                worker_id=open_worker.id,
                check_in=now,
                observation="Registro fora da tolerancia com erro de 7 minutos",
            )
        )
        db.session.add(
            ThirdPartyCheckIn(
                condominium_id=1,
                worker_id=checked_out_worker.id,
                check_in=now,
                check_out=now + timedelta(hours=8),
            )
        )
        db.session.commit()
        work_date = now.date().isoformat()

    response = auth.get(f"/terceiros/?condominium_id=1&work_date={work_date}")

    assert response.status_code == 200
    assert b"Larissa Oliveira" in response.data
    assert b"Jacob Jones" in response.data
    assert b"Marcelo Ramon" in response.data
    assert b"Portaria Segura" in response.data
    assert b"Check-In aberto" in response.data
    assert b"Check-Out realizado" in response.data
    assert b"Em F&eacute;rias" in response.data
    assert b"Dia da semana filtrado" in response.data
    assert b"Registro fora da tolerancia com erro de 7 minutos" in response.data
    assert b"09:01 - aberto" in response.data
    assert b"09:01 - 17:01" in response.data


def test_third_parties_monitoring_only_lists_workers_scheduled_for_selected_weekday(auth, app):
    supplier_id = create_supplier(app)
    with app.app_context():
        work_date = local_now().date()
        scheduled_worker = ThirdPartyWorker(
            condominium_id=1,
            provider_name="Prestador Escalado",
            service_type="Portaria",
            supplier_id=supplier_id,
        )
        unscheduled_worker = ThirdPartyWorker(
            condominium_id=1,
            provider_name="Prestador Fora da Escala",
            service_type="ASG",
            supplier_id=supplier_id,
        )
        mark_worker_for_date(scheduled_worker, work_date)
        db.session.add_all([scheduled_worker, unscheduled_worker])
        db.session.commit()

    response = auth.get(f"/terceiros/?condominium_id=1&work_date={work_date.isoformat()}")
    monitoring_html = response.data.split(b"Quem est")[1]

    assert response.status_code == 200
    assert b"Prestador Escalado" in monitoring_html
    assert b"Prestador Fora da Escala" not in monitoring_html


def test_third_parties_monitoring_respects_entry_tolerance(auth, app, monkeypatch):
    supplier_id = create_supplier(app)
    work_date = datetime(2026, 8, 10, 8, 4).date()
    with app.app_context():
        worker = ThirdPartyWorker(
            condominium_id=1,
            provider_name="Prestador Tolerancia Entrada",
            entry_time=time(8, 0),
            exit_time=time(17, 0),
            service_type="Portaria",
            supplier_id=supplier_id,
        )
        mark_worker_for_date(worker, work_date)
        db.session.add(worker)
        db.session.commit()

    monkeypatch.setattr("app.third_parties.routes.local_now", lambda: datetime(2026, 8, 10, 8, 4))
    response = auth.get("/terceiros/?condominium_id=1")
    monitoring_html = response.data.split(b"Quem est")[1]
    assert b"Prestador Tolerancia Entrada" not in monitoring_html

    monkeypatch.setattr("app.third_parties.routes.local_now", lambda: datetime(2026, 8, 10, 8, 6))
    response = auth.get("/terceiros/?condominium_id=1")
    monitoring_html = response.data.split(b"Quem est")[1]
    assert b"Prestador Tolerancia Entrada" in monitoring_html
    assert b"N&atilde;o chegou" in monitoring_html


def test_third_parties_monitoring_marks_checkout_overdue_after_exit_tolerance(auth, app, monkeypatch):
    supplier_id = create_supplier(app)
    work_date = datetime(2026, 8, 10, 17, 6).date()
    with app.app_context():
        worker = ThirdPartyWorker(
            condominium_id=1,
            provider_name="Prestador Saida Pendente",
            entry_time=time(8, 0),
            exit_time=time(17, 0),
            service_type="Portaria",
            supplier_id=supplier_id,
        )
        mark_worker_for_date(worker, work_date)
        db.session.add(worker)
        db.session.flush()
        db.session.add(
            ThirdPartyCheckIn(
                condominium_id=1,
                worker_id=worker.id,
                check_in=datetime(2026, 8, 10, 8, 0),
            )
        )
        db.session.commit()

    monkeypatch.setattr("app.third_parties.routes.local_now", lambda: datetime(2026, 8, 10, 17, 6))
    response = auth.get("/terceiros/?condominium_id=1")

    assert response.status_code == 200
    assert b"Prestador Saida Pendente" in response.data
    assert b"Sa&iacute;da pendente" in response.data


def test_third_parties_pdf_report_allows_absence_status_override(auth, app):
    supplier_id = create_supplier(app)
    with app.app_context():
        open_worker = ThirdPartyWorker(
            condominium_id=1,
            provider_name="Prestador Presente",
            entry_time=time(8, 0),
            exit_time=time(17, 0),
            service_type="Portaria",
            supplier_id=supplier_id,
        )
        absent_worker = ThirdPartyWorker(
            condominium_id=1,
            provider_name="Prestador Ausente",
            entry_time=time(9, 0),
            exit_time=time(18, 0),
            service_type="ASG",
            supplier_id=supplier_id,
            ferias=True,
        )
        db.session.add_all([open_worker, absent_worker])
        db.session.flush()
        now = local_now().replace(hour=8, minute=5, second=0, microsecond=0)
        mark_worker_for_date(open_worker, now.date())
        mark_worker_for_date(absent_worker, now.date())
        db.session.flush()
        db.session.add(
            ThirdPartyCheckIn(
                condominium_id=1,
                worker_id=open_worker.id,
                check_in=now,
                observation="Registro fora da tolerancia com erro de 7 minutos",
            )
        )
        db.session.commit()
        work_date = now.date().isoformat()
        absent_worker_id = absent_worker.id

    response = auth.get(
        f"/terceiros/relatorio.pdf?condominium_id=1&work_date={work_date}&status_{absent_worker_id}=Ausencia/Falta"
    )

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    reader = PdfReader(BytesIO(response.data))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    total_pages = len(reader.pages)
    assert all(f"{page_number}/{total_pages}" in (page.extract_text() or "") for page_number, page in enumerate(reader.pages, 1))
    assert "Relatorio de Terceiros Trabalhando" in text
    assert "Prestador Presente" in text
    assert "Check-In aberto" in text
    assert "Registro fora da" in text
    assert "tolerancia com erro de 7" in text
    assert "minutos" in text
    assert "Prestador Ausente" in text
    assert "Em Ferias" in text
    assert "Ausencia/Falta" not in text
