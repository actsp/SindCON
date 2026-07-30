def test_tasks_page(auth):
    r = auth.get("/operacoes/tarefas/pendencia")
    assert r.status_code == 200
    assert "Pendências".encode("utf-8") in r.data


def test_purchase_page_quotes(auth, app, monkeypatch):
    from app.extensions import db
    from app.models import GenericTask
    import app.operations.routes as routes

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="compra",
            title="Smart TV LED 32",
            priority="media",
            status="solicitado",
            estimated_value=1000,
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    def fake_quotes(rows):
        return {
            task_id: {
                "available": True,
                "signal": "✅",
                "status": "Dentro",
                "average_price_text": "R$ 950,00",
                "minimum_price": 900,
                "maximum_price": 1200,
                "link": "https://example.com/produto",
            }
        }

    monkeypatch.setattr(routes, "quote_purchase_tasks", fake_quotes)
    r = auth.get("/operacoes/tarefas/compra")
    assert r.status_code == 200
    assert b"Valor medio" in r.data
    assert "✅ Dentro".encode("utf-8") in r.data
    assert b"https://example.com/produto" in r.data


def test_purchase_page_classifies_item_fund_and_balance(auth, app, monkeypatch):
    from pathlib import Path

    from app.extensions import db
    from app.leitor_ocr import contas_fundos_db
    from app.models import GenericTask
    import app.operations.routes as routes

    db_path = Path(app.instance_path) / "Contas_e_Fundos_test.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.214,80 55,35 0,00 1.270,15",
            }
        },
    )

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="compra",
            title="Smart TV LED 32",
            priority="media",
            status="solicitado",
            estimated_value=1000,
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    monkeypatch.setattr(
        routes,
        "quote_purchase_tasks",
        lambda rows: {
            task_id: {
                "available": False,
                "signal": "",
                "status": "Sem cotacao",
                "average_price_text": "Nao disponivel",
                "minimum_price": None,
                "maximum_price": None,
                "link": "",
            }
        },
    )
    r = auth.get("/operacoes/tarefas/compra")
    assert r.status_code == 200
    assert b"fundo_de_benfeitorias" in r.data
    assert b'<option value="fundo_de_benfeitorias" selected>' in r.data
    assert b"Saldo_Fundo" in r.data
    assert b"1.270,15" in r.data


def test_update_purchase_estimated_value(auth, app, monkeypatch):
    from app.extensions import db
    from app.models import GenericTask
    import app.operations.routes as routes

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="compra",
            title="Cabo HDMI",
            priority="media",
            status="solicitado",
            estimated_value=25,
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    def fake_quote(task):
        return {
            "available": True,
            "signal": "✅",
            "status": "Dentro",
            "average_price_text": "R$ 40,00",
            "minimum_price": 30,
            "maximum_price": 50,
            "link": "https://example.com/novo",
            "error": "",
        }

    monkeypatch.setattr(routes, "quote_purchase_task", fake_quote)
    r = auth.post(f"/operacoes/tarefas/compra/{task_id}/valor-estimado", data={
        "estimated_value": "42.50",
    }, headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True
    assert data["quote"]["status"] == "Dentro"
    assert data["quote"]["average_price_text"] == "R$ 40,00"
    with app.app_context():
        task = db.session.get(GenericTask, task_id)
        assert float(task.estimated_value) == 42.5


def test_update_purchase_fund_select(auth, app, monkeypatch, tmp_path):
    from app.extensions import db
    from app.leitor_ocr import contas_fundos_db
    from app.models import GenericTask

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_manutencao": {
                "texto": "FUNDO DE MANUTENCAO",
                "valor": "65.553,48",
                "linha": "FUNDO DE MANUTENCAO 61.335,07 4.218,41 0,00 65.553,48",
            }
        },
    )

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="compra",
            title="Smart TV LED 32",
            priority="media",
            status="solicitado",
            estimated_value=1000,
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/fundo",
        data={"selected_fund": "fundo_de_manutencao"},
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )

    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True
    assert data["selected_fund"] == "fundo_de_manutencao"
    assert data["Saldo_Fundo"] == "65.553,48"

    with app.app_context():
        task = db.session.get(GenericTask, task_id)
        assert task.selected_fund == "fundo_de_manutencao"


def test_purchase_fund_balance_is_sequential_by_description(app, monkeypatch):
    from decimal import Decimal

    from app.models import GenericTask
    from app.operations.fund_classifier import classificar_compras_por_fundo
    import app.operations.fund_classifier as fund_classifier

    first_task = GenericTask(
        id=1,
        condominium_id=1,
        module="compra",
        title="Smart TV LED 32",
        description="Academia",
        estimated_value=Decimal("100.00"),
    )
    second_task = GenericTask(
        id=2,
        condominium_id=1,
        module="compra",
        title="Espelhos para academia",
        description="Bebedouro",
        estimated_value=Decimal("50.00"),
    )

    monkeypatch.setattr(
        fund_classifier,
        "latest_saldos_fundos",
        lambda: {"fundo_de_benfeitorias": "1.270,15"},
    )

    results = classificar_compras_por_fundo([second_task, first_task])

    assert results[1]["fundo_de_benfeitorias"] == "fundo_de_benfeitorias"
    assert results[1]["Saldo_Fundo"] == "1.270,15"
    assert results[1]["Saldo_Fundo_Pos_Compra"] == "1.170,15"
    assert results[1]["Saldo_Fundo_Pos_Compra_Status"] == "com_saldo"
    assert results[2]["fundo_de_benfeitorias"] == "fundo_de_benfeitorias"
    assert results[2]["Saldo_Fundo"] == "1.170,15"
    assert results[2]["Saldo_Fundo_Pos_Compra"] == "1.120,15"
    assert results[2]["Saldo_Fundo_Pos_Compra_Status"] == "com_saldo"


def test_purchase_fund_post_balance_status_when_negative(app, monkeypatch):
    from decimal import Decimal

    from app.models import GenericTask
    from app.operations.fund_classifier import classificar_compras_por_fundo
    import app.operations.fund_classifier as fund_classifier

    task = GenericTask(
        id=1,
        condominium_id=1,
        module="compra",
        title="Smart TV LED 32",
        description="Academia",
        estimated_value=Decimal("2000.00"),
    )

    monkeypatch.setattr(
        fund_classifier,
        "latest_saldos_fundos",
        lambda: {"fundo_de_benfeitorias": "1.270,15"},
    )

    results = classificar_compras_por_fundo([task])

    assert results[1]["Saldo_Fundo_Pos_Compra"] == "-729,85"
    assert results[1]["Saldo_Fundo_Pos_Compra_Status"] == "sem_saldo"


def test_purchase_page_shows_ocr_accounts_and_funds(auth, monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_reserva_legal": {
                "texto": "FUNDO DE RESERVA LEGAL",
                "valor": "427.995,41",
                "linha": "FUNDO DE RESERVA LEGAL 417.324,11 18.272,05 7.600,75 427.995,41",
            }
        },
    )
    r = auth.get("/operacoes/tarefas/compra")
    assert r.status_code == 200
    assert b"Contas_e_Fundos.db" in r.data
    assert b"fundo_de_reserva_legal" in r.data
    assert b"427.995,41" in r.data


def test_purchase_page_does_not_show_duplicate_ocr_accounts(auth, monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    grupo = {
        "ordinario": {
            "texto": "ORDINARIO",
            "valor": "38.793,80",
            "linha": "ORDINARIO 39.097,43 249.239,91 249.543,54 38.793,80",
        }
    }
    assert contas_fundos_db.save_grupos_saldo("boleto.pdf", grupo) == 1
    assert contas_fundos_db.save_grupos_saldo("boleto.pdf", grupo) == 0
    r = auth.get("/operacoes/tarefas/compra")
    assert r.status_code == 200
    assert r.data.count(b"ordinario") == 1


def test_edit_administrative_demand(auth, app):
    from app.extensions import db
    from app.models import GenericTask

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="demanda",
            title="Documento antigo",
            priority="media",
            status="solicitado",
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    r = auth.post(f"/operacoes/tarefas/demanda/{task_id}/editar", data={
        "title": "Atualizar AVCB",
        "description": "Conferir documentacao",
        "priority": "alta",
        "status": "em_andamento",
        "origin": "Conselho",
        "category": "Documentos",
        "due_date": "2026-08-10",
        "next_action": "Solicitar certidao",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert "Atualizar AVCB".encode("utf-8") in r.data

    with app.app_context():
        task = db.session.get(GenericTask, task_id)
        assert task.title == "Atualizar AVCB"
        assert task.priority == "alta"
        assert task.status == "em_andamento"
        assert task.category == "Documentos"


def test_delete_administrative_demand(auth, app):
    from app.extensions import db
    from app.models import GenericTask

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="demanda",
            title="Remover demanda",
            priority="media",
            status="solicitado",
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    r = auth.post(f"/operacoes/tarefas/demanda/{task_id}/excluir", follow_redirects=True)
    assert r.status_code == 200

    with app.app_context():
        assert db.session.get(GenericTask, task_id) is None


def test_supplier_crud(auth, app):
    from app.extensions import db
    from app.models import Supplier

    r = auth.post("/operacoes/fornecedores", data={
        "name": "Hidraulica Predial",
        "specialty": "Hidraulica",
        "document": "12.345.678/0001-90",
        "email": "contato@hidraulica.test",
        "phone": "(11) 4000-1000",
        "sla_hours": "12",
        "rating": "4.5",
        "active": "1",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert "Hidraulica Predial".encode("utf-8") in r.data

    with app.app_context():
        supplier = db.session.scalar(db.select(Supplier).where(Supplier.name == "Hidraulica Predial"))
        supplier_id = supplier.id

    r = auth.post(f"/operacoes/fornecedores/{supplier_id}/editar", data={
        "name": "Hidraulica Atualizada",
        "specialty": "Bombas",
        "document": "12.345.678/0001-90",
        "email": "novo@hidraulica.test",
        "phone": "(11) 4000-2000",
        "sla_hours": "8",
        "rating": "4.8",
        "active": "1",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert "Hidraulica Atualizada".encode("utf-8") in r.data

    with app.app_context():
        supplier = db.session.get(Supplier, supplier_id)
        assert supplier.specialty == "Bombas"
        assert supplier.sla_hours == 8

    r = auth.post(f"/operacoes/fornecedores/{supplier_id}/excluir", follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        assert db.session.get(Supplier, supplier_id) is None


def test_create_incident(auth):
    r = auth.post("/operacoes/ocorrencias", data={
        "incident_type": "Convivência",
        "priority": "urgente",
        "occurred_date": "2026-07-17",
        "description": "Teste",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert "Teste".encode() in r.data


def test_agenda(auth):
    r = auth.get("/operacoes/agenda")
    assert r.status_code == 200


def test_dashboard_charts(auth):
    r = auth.get("/")
    assert r.status_code == 200
    assert "Status de Manutenções".encode("utf-8") in r.data
    assert b"dashboardChart1" in r.data


def test_pdf_report(auth):
    r = auth.get("/relatorios/ordens.pdf")
    assert r.status_code == 200
    assert r.mimetype == "application/pdf"
