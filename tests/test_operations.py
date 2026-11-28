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


def test_purchase_check_column_toggles_bought_status(auth, app, monkeypatch):
    from app.extensions import db
    from app.models import GenericTask
    import app.operations.routes as routes

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="compra",
            title="Material comprado",
            priority="media",
            status="solicitado",
            estimated_value=25,
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    monkeypatch.setattr(routes, "quote_purchase_tasks", lambda rows: {})
    r = auth.get("/operacoes/tarefas/compra")
    assert r.status_code == 200
    assert b"<th>CHK</th>" in r.data
    assert f"/operacoes/tarefas/compra/{task_id}/comprado".encode() in r.data
    assert f"/operacoes/tarefas/compra/{task_id}/excluir".encode() in r.data
    assert b"> Excluir" in r.data

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/comprado",
        data={"checked": "1"},
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True
    assert data["status"] == "comprado"
    assert data["status_label"] == "Comprado"
    assert data["checked"] is True

    with app.app_context():
        task = db.session.get(GenericTask, task_id)
        assert task.status == "comprado"
        assert task.previous_status == "solicitado"

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/comprado",
        data={"checked": "0"},
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True
    assert data["status"] == "solicitado"
    assert data["status_label"] == "solicitado"
    assert data["checked"] is False

    with app.app_context():
        task = db.session.get(GenericTask, task_id)
        assert task.status == "solicitado"
        assert task.previous_status is None


def test_purchase_checkbox_updates_recognized_fund_balance(auth, app, monkeypatch, tmp_path):
    from app.extensions import db
    from app.leitor_ocr import contas_fundos_db
    from app.models import GenericTask
    import app.operations.routes as routes

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.270,15",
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
            estimated_value=100,
            selected_fund="fundo_de_benfeitorias",
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    monkeypatch.setattr(routes, "quote_purchase_tasks", lambda rows: {})

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/comprado",
        data={"checked": "1"},
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True
    assert data["balance"]["applied"] is True
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.170,15"

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/comprado",
        data={"checked": "1"},
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )
    assert r.status_code == 200
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.170,15"

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/comprado",
        data={"checked": "0"},
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )
    assert r.status_code == 200
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.270,15"


def test_purchase_checkbox_blocks_when_resulting_fund_balance_is_not_positive(auth, app, monkeypatch, tmp_path):
    from app.extensions import db
    from app.leitor_ocr import contas_fundos_db
    from app.models import GenericTask

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "100,00",
                "linha": "FUNDO DE BENFEITORIAS 100,00",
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
            estimated_value=100,
            selected_fund="fundo_de_benfeitorias",
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/comprado",
        data={"checked": "1"},
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )

    assert r.status_code == 400
    data = r.get_json()
    assert data["ok"] is False
    assert data["checked"] is False
    assert data["status"] == "em_cotacao"
    assert data["status_label"] == "Em cotação"
    assert data["error"] == "ATENÇÃO! Não é possível efetivar a compra deste item pois o saldo resultante será negativo."
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "100,00"

    with app.app_context():
        task = db.session.get(GenericTask, task_id)
        assert task.status == "em_cotacao"
        assert task.previous_status is None

    r = auth.get("/operacoes/tarefas/compra")
    assert r.status_code == 200
    assert b"Em cota" in r.data


def test_purchase_page_shows_updated_fund_balance_after_bought_checkbox(auth, app, monkeypatch, tmp_path):
    from app.extensions import db
    from app.leitor_ocr import contas_fundos_db
    from app.models import GenericTask
    import app.operations.routes as routes

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.270,15",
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
            estimated_value=100,
            selected_fund="fundo_de_benfeitorias",
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    monkeypatch.setattr(routes, "quote_purchase_tasks", lambda rows: {})
    auth.post(
        f"/operacoes/tarefas/compra/{task_id}/comprado",
        data={"checked": "1"},
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )

    r = auth.get("/operacoes/tarefas/compra")

    assert r.status_code == 200
    assert b"Dados atualizados em Contas_e_Fundos.db." in r.data
    assert b"1.170,15" in r.data
    assert b"OCR: 1.270,15" in r.data


def test_admin_can_manually_update_fund_balance_from_purchase_page(auth, monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.270,15",
            }
        },
    )

    r = auth.post(
        "/operacoes/tarefas/compra/fundos/fundo_de_benfeitorias/saldo",
        data={"valor_reconhecido": "1.300,00"},
        follow_redirects=True,
    )

    assert r.status_code == 200
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.300,00"
    assert b"ajuste_manual" in r.data
    assert b"1.300,00" in r.data


def test_purchase_status_options_include_bought(auth, app, monkeypatch):
    from app.extensions import db
    from app.models import GenericTask
    import app.operations.routes as routes

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="compra",
            title="Compra concluida",
            priority="media",
            status="comprado",
            estimated_value=25,
        )
        db.session.add(task)
        db.session.commit()

    monkeypatch.setattr(routes, "quote_purchase_tasks", lambda rows: {})
    r = auth.get("/operacoes/tarefas/compra")
    assert r.status_code == 200
    assert b'<option value="comprado" selected>' in r.data
    assert b"<option>comprado</option>" in r.data
    assert b'<option value="em_cotacao"' in r.data
    assert b"Em cota" in r.data
    assert b"checked" in r.data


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
    assert r.data.count(b"ORDINARIO") == 1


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


def test_delete_bought_purchase_reverts_fund_balance(auth, app, monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db
    from app.extensions import db
    from app.models import GenericTask

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.270,15",
            }
        },
    )

    with app.app_context():
        task = GenericTask(
            condominium_id=1,
            module="compra",
            title="Porta de vidro",
            priority="media",
            status="em_cotacao",
            estimated_value="100.00",
            selected_fund="fundo_de_benfeitorias",
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/comprado",
        data={"checked": "1"},
    )
    assert r.status_code == 200
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.170,15"

    r = auth.post(
        f"/operacoes/tarefas/compra/{task_id}/excluir",
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert "Compra excluída e saldo do fundo atualizado".encode("utf-8") in r.data
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.270,15"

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
    assert b"agenda-month-grid" in r.data
    assert b"Google Link" in r.data


def test_agenda_creates_event_with_google_link(auth):
    r = auth.post(
        "/operacoes/agenda",
        data={
            "title": "Reuniao de Conselho",
            "event_type": "reuniao",
            "start_at": "2026-08-24T16:45",
            "end_at": "2026-08-24T17:30",
            "location": "Sala de reunioes",
            "description": "Pauta mensal",
        },
        follow_redirects=True,
    )

    assert r.status_code == 200
    assert b"Reuniao de Conselho" in r.data
    assert b"Google Link" in r.data
    assert b"https://www.google.com/calendar/render" in r.data
    assert b"action=TEMPLATE" in r.data
    assert b"text=Reuniao+de+Conselho" in r.data


def test_knowledge_base_crud_filters_and_actions(auth, app):
    from app.extensions import db
    from app.models import KnowledgeBase

    r = auth.get("/operacoes/base-informacoes")
    assert r.status_code == 200
    assert b"Base de Informa" in r.data
    assert b"Novo item da base" in r.data

    r = auth.post(
        "/operacoes/base-informacoes",
        data={
            "title": "Procedimento de Emergencia",
            "category": "Seguranca",
            "version": "1.0",
            "content": "Acionar sindico e registrar ocorrencia.",
            "file_path": "https://example.com/manual",
            "active": "1",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"Procedimento de Emergencia" in r.data
    assert b"Seguranca" in r.data
    assert b"Abrir" in r.data

    with app.app_context():
        item = db.session.scalar(db.select(KnowledgeBase).where(KnowledgeBase.title == "Procedimento de Emergencia"))
        item_id = item.id
        assert item.active is True

    r = auth.get("/operacoes/base-informacoes?q=Emergencia&category=Seguranca&status=ativos")
    assert r.status_code == 200
    assert b"Procedimento de Emergencia" in r.data

    r = auth.post(
        f"/operacoes/base-informacoes/{item_id}/editar",
        data={
            "title": "Procedimento de Incendio",
            "category": "Emergencia",
            "version": "1.1",
            "content": "Isolar area e chamar bombeiros.",
            "file_path": "",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"Procedimento de Incendio" in r.data

    with app.app_context():
        item = db.session.get(KnowledgeBase, item_id)
        assert item.category == "Emergencia"
        assert item.version == "1.1"
        assert item.active is False

    r = auth.post(f"/operacoes/base-informacoes/{item_id}/status", follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        assert db.session.get(KnowledgeBase, item_id).active is True

    r = auth.post(f"/operacoes/base-informacoes/{item_id}/excluir", follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        assert db.session.get(KnowledgeBase, item_id) is None


def test_dashboard_charts(auth):
    r = auth.get("/")
    assert r.status_code == 200
    assert "Status de Manutenções".encode("utf-8") in r.data
    assert b"dashboardChart1" in r.data


def test_pdf_report(auth):
    r = auth.get("/relatorios/ordens.pdf")
    assert r.status_code == 200
    assert r.mimetype == "application/pdf"
    assert "attachment" not in (r.headers.get("Content-Disposition") or "")


def test_pdf_report_lists_maintenance_by_operational_dates(auth, app, tmp_path):
    from datetime import date, datetime, time
    from io import BytesIO

    from pypdf import PdfReader

    from app.extensions import db
    from app.models import GenericTask, Incident, WorkOrder

    with app.app_context():
        order = WorkOrder(
            condominium_id=1,
            author_id=1,
            title="Manutencao por prazo",
            supplier_name="Fornecedor Teste",
            service_type="corretiva",
            description="Criada antes do periodo, mas vencendo no periodo.",
            priority="media",
            status="aberta",
            due_date=date(2026, 8, 10),
            scheduled_date=date(2026, 8, 9),
            estimated_cost=1234.56,
        )
        pending = GenericTask(
            condominium_id=1,
            module="pendencia",
            title="Portao com sensor falhando",
            description="Sensor falha ao fechar depois das 18h.",
            priority="alta",
            status="aberta",
            origin="Morador",
            category="Seguranca",
            due_date=date(2026, 8, 11),
            next_action="Acionar manutencao",
            estimated_value=250,
        )
        incident = Incident(
            condominium_id=1,
            incident_type="Barulho",
            status="aberta",
            priority="media",
            occurred_date=date(2026, 8, 12),
            occurred_time=time(22, 30),
            description="Som alto apos o horario permitido.",
            location="Salao de festas",
            unit="1201",
            resident="Morador Teste",
            visitor_provider="Visitante Teste",
            verbal_warning=True,
            written_warning=False,
            fine=True,
            internal_notes="Registrar reincidencia.",
        )
        db.session.add(order)
        db.session.add(pending)
        db.session.add(incident)
        db.session.flush()
        order.created_at = datetime(2026, 7, 15, 10, 0)
        order.updated_at = datetime(2026, 7, 15, 10, 0)
        db.session.commit()

    response = auth.get("/relatorios/ordens.pdf?date_from=2026-08-01&date_to=2026-08-31")

    assert response.status_code == 200
    reader = PdfReader(BytesIO(response.data))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    total_pages = len(reader.pages)
    assert all(f"{page_number}/{total_pages}" in (page.extract_text() or "") for page_number, page in enumerate(reader.pages, 1))
    assert "Manuten" in text
    assert "Pend" in text
    assert "Ocorr" in text
    assert "Fornecedor" in text
    assert "Custo estimado" in text
    assert "Data programada" in text
    assert "Data Limite" in text
    assert "Técnica" in text or "T�cnica" in text
    assert "Manutencao por prazo" in text
    assert "Fornecedor Teste" in text
    assert "1.234,56" in text
    assert "09/08/2026" in text
    assert "10/08/2026" in text
    assert "Criada antes do periodo, mas vencendo no periodo" in text
    assert "Lista de Pend" in text
    assert "Portao" in text
    assert "sensor" in text
    assert "falhando" in text
    assert "Sensor falha" in text
    assert "18h" in text
    assert "Acionar" in text
    assert "manutencao" in text
    assert "Lista de Ocorr" in text
    assert "Barulho" in text
    assert "Som alto" in text
    assert "horario permitido" in text
    assert "Salao" in text
    assert "festas" in text
    assert "Registrar" in text
    assert "reincidencia" in text
    assert "Nenhuma manutencao encontrada no periodo" not in text


def test_reports_index(auth):
    r = auth.get("/relatorios/")
    assert r.status_code == 200
    assert b"Relat" in r.data
    assert b'name="date_from"' in r.data
    assert b'name="date_to"' in r.data
    assert b"/relatorios/ordens.pdf" in r.data
    assert b"Manuten&ccedil;&otilde;es, Pend&ecirc;ncias e Ocorr&ecirc;ncias" in r.data
    assert b"/relatorios/terceiros.pdf" in r.data
    assert b"/relatorios/residuos.pdf" in r.data


def test_reports_module_exposes_third_parties_and_waste_reports(auth):
    third_parties = auth.get("/relatorios/terceiros.pdf")
    assert third_parties.status_code == 302
    assert "/terceiros/relatorio.pdf" in third_parties.headers["Location"]
    assert "date_from=" in third_parties.headers["Location"]
    assert "date_to=" in third_parties.headers["Location"]

    waste = auth.get("/relatorios/residuos.pdf")
    assert waste.status_code == 302
    assert "/gestao-residuos/relatorio.pdf" in waste.headers["Location"]
    assert "date_from=" in waste.headers["Location"]
    assert "date_to=" in waste.headers["Location"]
