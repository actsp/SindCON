from io import BytesIO
from app.extensions import db
from app.models import AuditLog, Location, Supplier, User, WorkOrder


def test_create_order(auth, app):
    with app.app_context():
        location_id = db.session.execute(db.select(Location.id)).scalar()
        supplier = Supplier(condominium_id=1, name="Fornecedor teste", specialty="Hidraulica", active=True)
        db.session.add(supplier)
        db.session.commit()
        supplier_id = supplier.id
    r = auth.post("/manutencao/ordens/nova", data={
        "title": "Teste OS",
        "service_type": "civil",
        "category": "corretiva",
        "location_name": "Portaria",
        "asset_name": "Bomba da piscina",
        "supplier_id": supplier_id,
        "responsible_name": "Será realizada(o) pela Construtora",
        "description": "Descrição teste",
        "priority": "media",
        "status": "aberta",
        "is_recurring": "0",
        "is_scheduled": "0",
        "estimated_cost": "100",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert "Teste OS".encode() in r.data
    with app.app_context():
        order = db.session.scalar(db.select(WorkOrder).where(WorkOrder.title == "Teste OS"))
        assert order is not None
        assert order.status == "aberta"
        assert order.kanban_column_id == "aberta"
        assert order.version == 1
        assert order.responsible_type == "construtora"
        assert order.assigned_to_id is None
        assert order.responsible_name == "Será realizada(o) pela Construtora"
        assert order.location_name == "Portaria"
        assert order.asset_name == "Bomba da piscina"
        assert order.supplier_id == supplier_id
        audit = db.session.scalar(db.select(AuditLog).where(
            AuditLog.action == "record.created",
            AuditLog.entity_type == "WorkOrder",
            AuditLog.entity_id == order.id,
        ))
        assert audit is not None
        assert audit.record_label == "Teste OS"


def test_kanban(auth):
    r = auth.get("/manutencao/kanban")
    assert r.status_code == 200
    assert b"Kanban" in r.data


def test_maintenance_move_endpoint(auth, app):
    with app.app_context():
        location_id = db.session.execute(db.select(Location.id)).scalar()
        user_id = db.session.execute(db.select(User.id)).scalar()
        supplier = Supplier(condominium_id=1, name="Elevadores ABC", specialty="Elevadores", active=True)
        db.session.add(supplier)
        db.session.flush()
        order = WorkOrder(
            condominium_id=1,
            location_id=location_id,
            author_id=user_id,
            title="Mover manutencao",
            service_type="manutencao",
            category="corretiva",
            description="Teste",
            priority="media",
            status="aberta",
            kanban_column_id="aberta",
            kanban_position=0,
            version=1,
        )
        db.session.add(order)
        db.session.commit()
        order_id = order.id
        supplier_id = supplier.id

    r = auth.patch(f"/api/v1/maintenances/{order_id}/move", json={
        "status": "em_andamento",
        "kanban_column_id": "em_andamento",
        "kanban_position": 0,
        "version": 1,
    })
    assert r.status_code == 200
    data = r.get_json()
    assert data["status"] == "em_andamento"
    assert data["kanban_column_id"] == "em_andamento"
    assert data["version"] == 2

    movements = auth.get(f"/api/v1/maintenances/{order_id}/movements")
    assert movements.status_code == 200
    assert movements.get_json()[0]["to_status"] == "em_andamento"
    with app.app_context():
        audit = db.session.scalar(db.select(AuditLog).where(
            AuditLog.action == "record.updated",
            AuditLog.entity_type == "WorkOrder",
            AuditLog.entity_id == order_id,
        ))
        assert audit is not None
        assert "status" in audit.details["changed"]


def test_delete_order_is_audited(auth, app):
    with app.app_context():
        location_id = db.session.execute(db.select(Location.id)).scalar()
        user_id = db.session.execute(db.select(User.id)).scalar()
        supplier = Supplier(condominium_id=1, name="Elevadores ABC", specialty="Elevadores", active=True)
        db.session.add(supplier)
        db.session.flush()
        order = WorkOrder(
            condominium_id=1,
            location_id=location_id,
            author_id=user_id,
            title="Excluir manutencao",
            service_type="manutencao",
            category="corretiva",
            description="Teste",
            priority="media",
            status="aberta",
            kanban_column_id="aberta",
            kanban_position=0,
            version=1,
        )
        db.session.add(order)
        db.session.commit()
        order_id = order.id
        supplier_id = supplier.id

    r = auth.post(f"/manutencao/ordens/{order_id}/excluir", follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        assert db.session.get(WorkOrder, order_id) is None
        audit = db.session.scalar(db.select(AuditLog).where(
            AuditLog.action == "record.deleted",
            AuditLog.entity_type == "WorkOrder",
            AuditLog.entity_id == order_id,
        ))
        assert audit is not None
        assert audit.record_label == "Excluir manutencao"


def test_edit_order(auth, app):
    with app.app_context():
        location_id = db.session.execute(db.select(Location.id)).scalar()
        user_id = db.session.execute(db.select(User.id)).scalar()
        supplier = Supplier(condominium_id=1, name="Elevadores ABC", specialty="Elevadores", active=True)
        db.session.add(supplier)
        db.session.flush()
        order = WorkOrder(
            condominium_id=1,
            location_id=location_id,
            author_id=user_id,
            title="Manutencao com erro",
            service_type="manutencao",
            category="corretiva",
            description="Texto errado",
            priority="media",
            status="aberta",
            kanban_column_id="aberta",
            kanban_position=0,
            version=1,
        )
        db.session.add(order)
        db.session.commit()
        order_id = order.id
        supplier_id = supplier.id

    r = auth.post(f"/manutencao/ordens/{order_id}/editar", data={
        "title": "Manutencao corrigida",
        "service_type": "pintura",
        "category": "preventiva",
        "location_name": "Torre A",
        "asset_name": "Elevador social",
        "supplier_id": supplier_id,
        "responsible_name": "Será realizada(o) pela Construtora",
        "description": "Texto corrigido",
        "priority": "alta",
        "status": "em_aprovacao",
        "is_recurring": "1",
        "is_scheduled": "1",
        "estimated_cost": "250",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert "Manutencao corrigida".encode() in r.data
    with app.app_context():
        order = db.session.get(WorkOrder, order_id)
        assert order.title == "Manutencao corrigida"
        assert order.priority == "alta"
        assert order.service_type == "pintura"
        assert order.status == "em_aprovacao"
        assert order.is_recurring is True
        assert order.is_scheduled is True
        assert order.responsible_type == "construtora"
        assert order.responsible_name == "Será realizada(o) pela Construtora"
        assert order.location_name == "Torre A"
        assert order.asset_name == "Elevador social"
        assert order.supplier_id == supplier_id
        assert order.version == 2
        audit = db.session.scalar(db.select(AuditLog).where(
            AuditLog.action == "record.updated",
            AuditLog.entity_type == "WorkOrder",
            AuditLog.entity_id == order_id,
        ))
        assert audit is not None
        assert "title" in audit.details["changed"]


def test_create_order_with_photo_renders_saved_image(auth, app):
    with app.app_context():
        location_id = db.session.execute(db.select(Location.id)).scalar()
    image = (BytesIO(b"fake image bytes"), "foto.jpg")
    r = auth.post("/manutencao/ordens/nova", data={
        "title": "Manutencao com foto",
        "service_type": "cftv_cameras",
        "category": "corretiva",
        "location_name": "Entrada principal",
        "asset_name": "Camera frontal",
        "supplier_id": 0,
        "responsible_name": "Equipe interna",
        "description": "Descricao com foto",
        "priority": "media",
        "status": "aberta",
        "is_recurring": "0",
        "is_scheduled": "0",
        "estimated_cost": "100",
        "image": image,
    }, content_type="multipart/form-data", follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        order = db.session.scalar(db.select(WorkOrder).where(WorkOrder.title == "Manutencao com foto"))
        assert order.cover_image
        assert f"/uploads/{order.cover_image}".encode() in r.data
