from pathlib import Path

from app.extensions import db
from app.models import FacialGuest
from app.third_parties.facial_repository import delete_facial_guest


PHOTO = "data:image/jpeg;base64,ZmFrZS1pbWFnZQ=="


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def test_guest_checkin_original_public_functions(tmp_path):
    from app.third_parties.guest_checkin import ACT_rec

    db_path = tmp_path / "db.json"
    cadastro = ACT_rec.cadastrar_convidado(
        nome="Maria Silva",
        email="MARIA@example.com",
        cpf="123.456.789-00",
        foto_base64=PHOTO,
        db_path=db_path,
    )
    sessao = ACT_rec.login_portaria("admin123")
    portaria = ACT_rec.carregar_portaria(sessao.token, db_path=db_path)
    resultado = ACT_rec.comparar_descritores_faciais(
        descritor_atual=[0.1, 0.2, 0.3],
        descritores_cadastrados=[
            {"guest": {"name": "A"}, "descriptor": [0.9, 0.9, 0.9]},
            {"guest": {"name": "B"}, "descriptor": [0.1, 0.2, 0.31]},
        ],
    )
    reset = ACT_rec.resetar_todas_bases(sessao.token, db_path=db_path)

    assert cadastro["created"] is True
    assert sessao.authenticated is True
    assert portaria["guestCount"] == 1
    assert resultado["guest"]["name"] == "B"
    assert reset["ok"] is True


def test_guest_checkin_api_flow(client, auth, app, tmp_path):
    db_path = tmp_path / "guest-checkin.json"
    app.config.update(
        GUEST_CHECKIN_DB_PATH=str(db_path),
        GUEST_CHECKIN_ADMIN_PASSWORD="senha-portaria",
        GUEST_CHECKIN_AUTH_TOKEN="token-portaria",
    )

    response = client.post(
        "/terceiros/convidados/cadastrar",
        json={
            "nome": "Visitante Recorrente",
            "email": "visitante@example.com",
            "cpf": "123.456.789-00",
            "consent_accepted": True,
            "foto_base64": PHOTO,
        },
    )
    assert response.status_code == 201
    guest = response.get_json()["guest"]
    assert guest["cpf"] == "12345678900"
    assert guest["consentAccepted"] is True

    response = auth.post("/terceiros/portaria/login", json={"senha": "senha-portaria"})
    assert response.status_code == 200
    token = response.get_json()["token"]
    assert token == "token-portaria"

    response = auth.get("/terceiros/convidados", headers=auth_header(token))
    assert response.status_code == 200
    assert response.get_json()["guests"][0]["name"] == "Visitante Recorrente"

    response = auth.get("/terceiros/portaria", headers=auth_header(token))
    assert response.status_code == 200
    assert response.get_json()["guestCount"] == 1

    response = auth.post(
        "/terceiros/portaria/acessos",
        headers=auth_header(token),
        json={"guestId": guest["id"], "status": "allowed", "confidence": 0.91},
    )
    assert response.status_code == 201
    assert response.get_json()["log"]["status"] == "allowed"

    response = auth.post(
        "/terceiros/portaria/comparar-facial",
        json={
            "descriptor": [0.1, 0.2, 0.3],
            "registeredDescriptors": [
                {"guest": {"name": "Visitante Recorrente"}, "descriptor": [0.1, 0.2, 0.31]},
            ],
        },
    )
    assert response.status_code == 200
    assert response.get_json()["match"]["guest"]["name"] == "Visitante Recorrente"

    response = auth.post("/terceiros/portaria/reset", headers=auth_header(token))
    assert response.status_code == 200
    assert response.get_json()["ok"] is True

    response = auth.get("/terceiros/portaria", headers=auth_header(token))
    assert response.status_code == 200
    assert response.get_json()["guestCount"] == 0


def test_guest_checkin_allows_registering_again_after_hard_facial_delete(client, auth, app):
    payload = {
        "nome": "Visitante Refeito",
        "email": "refeito@example.com",
        "cpf": "123.456.789-00",
        "consent_accepted": True,
        "foto_base64": PHOTO,
    }

    response = client.post("/terceiros/convidados/cadastrar", json=payload)
    assert response.status_code == 201
    first_public_id = response.get_json()["guest"]["id"]

    with app.app_context():
        guest = db.session.scalar(db.select(FacialGuest).where(FacialGuest.public_id == first_public_id))
        delete_facial_guest(guest, hard=True)

    response = client.post("/terceiros/convidados/cadastrar", json=payload)
    assert response.status_code == 201
    data = response.get_json()
    assert data["ok"] is True
    assert data["guest"]["name"] == "Visitante Refeito"
    assert data["guest"]["id"] != first_public_id


def test_guest_checkin_public_registration_page(client, app, tmp_path):
    app.config.update(GUEST_CHECKIN_DB_PATH=str(tmp_path / "guest-checkin.json"))

    response = client.get("/terceiros/convidados/cadastro")

    assert response.status_code == 200
    assert b"Cadastro facial de visitante/prestador" in response.data
    assert b'name="nome"' in response.data
    assert b'name="email"' in response.data
    assert b'name="cpf"' in response.data
    assert b'id="guest-photo-file"' in response.data
    assert b"/terceiros/convidados/cadastrar" in response.data


def test_guest_checkin_api_requires_token(auth, app, tmp_path):
    app.config.update(
        GUEST_CHECKIN_DB_PATH=str(tmp_path / "guest-checkin.json"),
        GUEST_CHECKIN_AUTH_TOKEN="token-portaria",
    )

    response = auth.get("/terceiros/convidados")

    assert response.status_code == 401
    assert response.get_json()["ok"] is False


def test_guest_checkin_api_allows_local_network_cors(auth, app, tmp_path):
    app.config.update(GUEST_CHECKIN_DB_PATH=str(tmp_path / "guest-checkin.json"))

    response = auth.post(
        "/terceiros/convidados/cadastrar",
        json={
            "nome": "Visitante Rede",
            "email": "rede@example.com",
            "cpf": "12345678900",
            "consent_accepted": True,
            "foto_base64": PHOTO,
        },
        headers={"Origin": "https://192.168.1.110:5051"},
    )

    assert response.status_code == 201
    assert response.headers["Access-Control-Allow-Origin"] == "https://192.168.1.110:5051"
    assert "Authorization" in response.headers["Access-Control-Allow-Headers"]
