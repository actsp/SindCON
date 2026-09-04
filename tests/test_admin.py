from app.extensions import db
from app.models import AuditLog, Condominium, GenericTask, Location, LoginHistory, User, WorkOrder
from app.timezone import local_now


def test_admin_dashboard(auth):
    response = auth.get("/admin/")
    assert response.status_code == 200
    assert b"Administracao" in response.data


def test_admin_create_user(auth, app):
    response = auth.post("/admin/usuarios/novo", data={
        "name": "Tecnico LGPD",
        "email": "tecnico.lgpd@test.com",
        "phone": "(11) 90000-0000",
        "role": "tecnico",
        "password": "123456",
        "active": "y",
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.email == "tecnico.lgpd@test.com"))
        assert user is not None
        assert user.role == "tecnico"
        assert db.session.scalar(db.select(AuditLog).where(AuditLog.action == "user.created")) is not None


def test_admin_can_create_and_edit_condominiums(auth, app):
    response = auth.post(
        "/admin/condominios",
        data={
            "name": "Residencial Novo",
            "cnpj": "12.345.678/0001-90",
            "address": "Rua A, 100",
            "active": "on",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Residencial Novo" in response.data
    with app.app_context():
        condominium = db.session.scalar(db.select(Condominium).where(Condominium.name == "Residencial Novo"))
        assert condominium is not None
        condominium_id = condominium.id

    response = auth.post(
        f"/admin/condominios/{condominium_id}/editar",
        data={
            "name": "Residencial Atualizado",
            "cnpj": "12.345.678/0001-90",
            "address": "Rua B, 200",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Residencial Atualizado" in response.data
    with app.app_context():
        condominium = db.session.get(Condominium, condominium_id)
        assert condominium.name == "Residencial Atualizado"
        assert condominium.address == "Rua B, 200"
        assert condominium.active is False


def test_login_history_records_success_and_failure(client, app):
    client.post("/login", data={"email": "admin@test.com", "password": "errada"})
    client.post("/login", data={"email": "admin@test.com", "password": "123456"})
    with app.app_context():
        rows = db.session.scalars(db.select(LoginHistory).order_by(LoginHistory.created_at)).all()
        assert [row.success for row in rows] == [False, True]


def test_login_history_uses_local_application_time(client, app):
    before = local_now()
    client.post("/login", data={"email": "admin@test.com", "password": "123456"})
    after = local_now()
    with app.app_context():
        row = db.session.scalar(db.select(LoginHistory).where(LoginHistory.success.is_(True)).order_by(LoginHistory.created_at.desc()))
        assert before <= row.created_at <= after


def test_admin_click_and_report(auth, app):
    click = auth.post("/admin/auditoria/clique", data={
        "label": "Botao de teste",
        "tag": "BUTTON",
        "page": "/admin/",
        "module": "admin",
    })
    assert click.status_code == 200
    report = auth.get("/admin/auditoria/relatorio.csv")
    assert report.status_code == 200
    assert b"Usuario;Data;Hora;Acao" in report.data
    with app.app_context():
        assert db.session.scalar(db.select(AuditLog).where(AuditLog.action == "ui.click")) is not None


def test_admin_reset_cleans_tenant_data_but_keeps_current_admin(auth, app):
    with app.app_context():
        admin = db.session.scalar(db.select(User).where(User.email == "admin@test.com"))
        location = db.session.scalar(db.select(Location))
        other = User(condominium_id=admin.condominium_id, name="Teste", email="teste@test.com", role="morador")
        other.set_password("123456")
        task = GenericTask(condominium_id=admin.condominium_id, module="pendencia", title="Apagar")
        order = WorkOrder(
            condominium_id=admin.condominium_id,
            location_id=location.id,
            author_id=admin.id,
            title="Apagar manutencao",
            service_type="manutencao",
            category="corretiva",
            description="Teste",
            priority="media",
            status="aberta",
            kanban_column_id="aberta",
            kanban_position=0,
            version=1,
        )
        audit = AuditLog(condominium_id=admin.condominium_id, user_id=admin.id, action="teste")
        db.session.add_all([other, task, order, audit])
        db.session.commit()

    bad = auth.post("/admin/reset", data={"confirmation": "errado"}, follow_redirects=True)
    assert bad.status_code == 200
    with app.app_context():
        assert db.session.scalar(db.select(GenericTask)) is not None

    response = auth.post("/admin/reset", data={"confirmation": "RESETAR"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        users = db.session.scalars(db.select(User)).all()
        assert len(users) == 1
        assert users[0].email == "admin@test.com"
        assert db.session.scalar(db.select(Location)) is None
        assert db.session.scalar(db.select(GenericTask)) is None
        assert db.session.scalar(db.select(WorkOrder)) is None
        assert db.session.scalar(db.select(AuditLog)) is None
        assert db.session.scalar(db.select(LoginHistory)) is None
