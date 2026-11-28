from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from maintenance_kanban_module import create_maintenance_blueprint


def build_app():
    app = Flask(__name__)
    app.secret_key = "test"
    app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    db = SQLAlchemy(app)
    app.register_blueprint(create_maintenance_blueprint(db=db), url_prefix="/manutencoes")
    with app.app_context():
        db.create_all()
    return app


def test_create_and_move_card_with_version_control():
    app = build_app()
    client = app.test_client()

    response = client.post(
        "/manutencoes/",
        data={
            "title": "Revisar elevador",
            "description": "Inspecao preventiva",
            "priority": "alta",
            "status": "aberta",
        },
    )
    assert response.status_code == 302

    page = client.get("/manutencoes/?view=kanban")
    assert page.status_code == 200
    assert b"Revisar elevador" in page.data
    assert b"kanban-board" in page.data

    board = client.get("/manutencoes/api/board").get_json()
    card = board["columns"][0]["items"][0]
    assert card["version"] == 1

    moved = client.patch(
        f"/manutencoes/api/{card['id']}/move",
        json={
            "status": "em_andamento",
            "kanban_column_id": "em_andamento",
            "kanban_position": 0,
            "version": 1,
        },
    )
    assert moved.status_code == 200
    assert moved.get_json()["version"] == 2

    stale = client.patch(
        f"/manutencoes/api/{card['id']}/move",
        json={
            "status": "concluida",
            "kanban_column_id": "concluida",
            "kanban_position": 0,
            "version": 1,
        },
    )
    assert stale.status_code == 409

    movements = client.get(f"/manutencoes/api/{card['id']}/movements").get_json()
    assert movements["movements"][0]["to_status"] == "em_andamento"
