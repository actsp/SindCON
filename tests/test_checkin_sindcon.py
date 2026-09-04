import sqlite3
from datetime import datetime
from io import BytesIO

import qrcode
from PIL import Image

from CheckIn_SindCON.app import DEFAULT_DATABASE, create_app


def init_checkin_db(path):
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE third_party_workers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            condominium_id INTEGER NOT NULL,
            worker_code TEXT,
            provider_name TEXT NOT NULL,
            cpf TEXT,
            email TEXT,
            entry_time TEXT,
            exit_time TEXT,
            service_type TEXT
        );

        CREATE TABLE third_party_checkins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            condominium_id INTEGER NOT NULL,
            worker_id INTEGER NOT NULL,
            check_in TEXT NOT NULL,
            check_out TEXT,
            source TEXT NOT NULL,
            observation TEXT
        );
        """
    )
    connection.execute(
        """
        INSERT INTO third_party_workers (
            condominium_id,
            worker_code,
            provider_name,
            cpf,
            email,
            entry_time,
            exit_time,
            service_type
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            1,
            "TER-001",
            "Joao Silva",
            "123.456.789-00",
            "joao@exemplo.com",
            "08:00",
            "17:00",
            "Portaria",
        ),
    )
    connection.commit()
    connection.close()


def create_facial_guest(client):
    response = client.post(
        "/facial-register",
        json={
            "nome": "Joao Silva",
            "email": "joao@exemplo.com",
            "cpf": "123.456.789-00",
            "consent_accepted": True,
            "foto_base64": "data:image/jpeg;base64,ZmFrZS1pbWFnZQ==",
        },
    )
    assert response.status_code in {200, 201}
    return response.get_json()


def test_checkin_sindcon_lookup_checkin_and_checkout(tmp_path):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.get("/?email=joao@exemplo.com&cpf=123.456.789-00")

    assert response.status_code == 200
    assert b"Joao Silva" in response.data
    assert b"08:00" in response.data
    assert b"17:00" in response.data
    assert b"Check-In" in response.data
    assert b"Check-Out" not in response.data
    assert b"Leitura por QR Code" in response.data
    assert b"Importar QR Code" in response.data
    assert b"Tirar foto do QR Code" in response.data
    assert b'id="qr-progress"' in response.data
    assert b'id="qr-progress-bar"' in response.data
    assert b'id="qr-progress-label"' in response.data
    assert b"/qrcode-scan" in response.data
    assert b'name="qrcode_image"' in response.data
    assert b'capture="environment"' in response.data
    assert b"Usar c" not in response.data
    assert b"qr-camera-start" not in response.data
    assert b"html5-qrcode" in response.data
    assert b"qrcode_scanner.js" in response.data
    assert b"Leitura por reconhecimento facial" in response.data
    assert b"facial_checkin.js" in response.data

    response = client.post(
        "/check-in",
        data={"email": "JOAO@EXEMPLO.COM", "cpf": "123.456.789-00"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Check-In aberto" in response.data
    assert b"Check-Out" in response.data
    connection = sqlite3.connect(db_path)
    row = connection.execute("SELECT check_in, check_out, source FROM third_party_checkins").fetchone()
    assert row[0]
    assert row[1] is None
    assert row[2] == "CheckIn_SindCON"
    connection.close()

    response = client.post(
        "/check-out",
        data={"email": "joao@exemplo.com", "cpf": "123.456.789-00"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Registros de hoje" in response.data
    connection = sqlite3.connect(db_path)
    row = connection.execute("SELECT check_in, check_out FROM third_party_checkins").fetchone()
    assert row[0]
    assert row[1]
    connection.close()


def test_checkin_sindcon_scans_uploaded_qrcode_photo(tmp_path):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()

    image = qrcode.make(
        "\n".join([
            "BEGIN:VCARD",
            "VERSION:3.0",
            "FN:Joao Silva",
            "EMAIL:joao@exemplo.com",
            "NOTE:123.456.789-00",
            "END:VCARD",
        ])
    )
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)

    response = client.post(
        "/qrcode-scan",
        data={"qrcode_image": (buffer, "qrcode.png")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"QR Code reconhecido" in response.data
    assert b"Joao Silva" in response.data
    assert b"08:00" in response.data
    assert b'data-qr-scan-status="success"' in response.data


def test_checkin_sindcon_scans_rotated_qrcode_photo(tmp_path):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()

    image = qrcode.make(
        "\n".join([
            "BEGIN:VCARD",
            "VERSION:3.0",
            "FN:Joao Silva",
            "EMAIL:joao@exemplo.com",
            "NOTE:123.456.789-00",
            "END:VCARD",
        ])
    ).convert("RGB")
    canvas = Image.new("RGB", (1200, 900), "white")
    image = image.resize((360, 360))
    canvas.paste(image, (410, 250))
    canvas = canvas.rotate(90, expand=True)
    buffer = BytesIO()
    canvas.save(buffer, format="JPEG", quality=88)
    buffer.seek(0)

    response = client.post(
        "/qrcode-scan",
        data={"qrcode_image": (buffer, "qrcode-foto.jpg")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"QR Code reconhecido" in response.data
    assert b"Joao Silva" in response.data


def test_checkin_sindcon_rejects_unknown_worker(tmp_path):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.get("/?email=nao@existe.com&cpf=000")

    assert response.status_code == 200
    assert b"Prestador n" in response.data


def test_checkin_sindcon_shows_database_path_error(tmp_path):
    db_path = tmp_path / "pasta-inexistente" / "sindcon.db"
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.get("/?email=joao@exemplo.com&cpf=123.456.789-00")

    assert response.status_code == 200
    assert b"Banco de dados indispon" in response.data
    assert b"CHECKIN_DATABASE_PATH" in response.data


def test_checkin_sindcon_ignores_placeholder_database_path(monkeypatch):
    monkeypatch.setenv("CHECKIN_DATABASE_PATH", r"C:\caminho\para\sindcon.db")

    app = create_app()

    assert app.config["DATABASE_PATH"] == str(DEFAULT_DATABASE.resolve())


def test_checkin_sindcon_uses_persistent_facial_tables_in_main_database(tmp_path):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.get("/facial-guests")

    assert response.status_code == 200
    assert response.get_json()["guestCount"] == 0


def test_checkin_sindcon_prefills_facial_registration_from_endpoint(tmp_path):
    app = create_app(tmp_path / "sindcon.db")
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.get(
        "/cadastro-facial?id=TER-001&nome=Joao+Silva&email=joao%40exemplo.com&cpf=123.456.789-00"
    )

    assert response.status_code == 200
    assert b"Cadastro Facial" in response.data
    assert b'name="prestador_id" value="TER-001" readonly' in response.data
    assert b'name="nome" value="Joao Silva"' in response.data
    assert b'name="email" type="email" value="joao@exemplo.com"' in response.data
    assert b'name="cpf" value="123.456.789-00"' in response.data
    assert b"facial_register.js" in response.data


def test_checkin_sindcon_facial_registration_saves_guest_photo(tmp_path):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.post(
        "/facial-register",
        json={
            "nome": "Joao Silva",
            "email": "joao@exemplo.com",
            "cpf": "123.456.789-00",
            "consent_accepted": True,
            "foto_base64": "data:image/jpeg;base64,ZmFrZS1pbWFnZQ==",
        },
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["ok"] is True
    assert data["guest"]["name"] == "Joao Silva"
    assert data["guest"]["cpf"] == "12345678900"

    response = client.get("/facial-guests")
    assert response.status_code == 200
    assert response.get_json()["guestCount"] == 1


def test_checkin_sindcon_records_observation_when_checkin_and_checkout_are_outside_tolerance(tmp_path, monkeypatch):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()

    monkeypatch.setattr("CheckIn_SindCON.app.current_datetime", lambda: datetime(2026, 8, 10, 8, 12))
    response = client.post(
        "/check-in",
        data={"email": "joao@exemplo.com", "cpf": "123.456.789-00"},
        follow_redirects=True,
    )
    assert response.status_code == 200

    connection = sqlite3.connect(db_path)
    row = connection.execute("SELECT observation FROM third_party_checkins").fetchone()
    assert row[0] == "Registro fora da tolerancia com erro de 7 minutos"
    connection.close()

    monkeypatch.setattr("CheckIn_SindCON.app.current_datetime", lambda: datetime(2026, 8, 10, 17, 9))
    response = client.post(
        "/check-out",
        data={"email": "joao@exemplo.com", "cpf": "123.456.789-00"},
        follow_redirects=True,
    )
    assert response.status_code == 200

    connection = sqlite3.connect(db_path)
    row = connection.execute("SELECT observation FROM third_party_checkins").fetchone()
    assert row[0] == (
        "Registro fora da tolerancia com erro de 7 minutos | "
        "Registro fora da tolerancia com erro de 4 minutos"
    )
    connection.close()


def test_checkin_sindcon_exposes_facial_guest_base_from_act_rec(tmp_path):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()
    create_facial_guest(client)

    response = client.get("/facial-guests")

    assert response.status_code == 200
    data = response.get_json()
    assert data["guestCount"] == 1
    assert data["guests"][0]["name"] == "Joao Silva"
    assert data["guests"][0]["cpf"] == "12345678900"
    assert data["guests"][0]["photo"].startswith("data:image/jpeg;base64,")


def test_checkin_sindcon_compares_facial_descriptors_with_act_rec(tmp_path):
    app = create_app(tmp_path / "sindcon.db")
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.post(
        "/facial-match",
        json={
            "descriptor": [0.10, 0.20, 0.30],
            "registeredDescriptors": [
                {"guest": {"id": "guest-1", "name": "Joao Silva"}, "descriptor": [0.10, 0.20, 0.31]},
                {"guest": {"id": "guest-2", "name": "Maria"}, "descriptor": [0.90, 0.90, 0.90]},
            ],
            "threshold": 0.10,
        },
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["match"]["guest"]["name"] == "Joao Silva"
    assert data["match"]["confidence"] > 0.98


def test_checkin_sindcon_registers_checkin_after_facial_match(tmp_path):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()
    guest_result = create_facial_guest(client)

    response = client.post(
        "/facial-check-in",
        json={"guest_id": guest_result["guest"]["id"], "confidence": 0.91},
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["action"] == "check_in"
    assert data["worker"]["provider_name"] == "Joao Silva"
    assert data["message"] == "Check-In registrado."

    connection = sqlite3.connect(db_path)
    row = connection.execute("SELECT source, observation FROM third_party_checkins").fetchone()
    assert row[0] == "CheckIn_SindCON_Facial"
    assert "Check-in liberado por reconhecimento facial" in row[1]
    connection.close()


def test_checkin_sindcon_facial_checkout_only_inside_exit_tolerance(tmp_path, monkeypatch):
    db_path = tmp_path / "sindcon.db"
    init_checkin_db(db_path)
    app = create_app(db_path)
    app.config["TESTING"] = True
    client = app.test_client()
    guest_result = create_facial_guest(client)

    monkeypatch.setattr("CheckIn_SindCON.app.current_datetime", lambda: datetime(2026, 8, 10, 8, 0))
    response = client.post(
        "/facial-check-in",
        json={"guest_id": guest_result["guest"]["id"], "confidence": 0.92},
    )
    assert response.status_code == 201
    assert response.get_json()["action"] == "check_in"

    monkeypatch.setattr("CheckIn_SindCON.app.current_datetime", lambda: datetime(2026, 8, 10, 12, 0))
    response = client.post(
        "/facial-check-in",
        json={"guest_id": guest_result["guest"]["id"], "confidence": 0.93},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["ok"] is False
    assert data["action"] == "already_open"
    assert "Check-Out facial permitido somente proximo ao horario de saida cadastrado" in data["message"]
    connection = sqlite3.connect(db_path)
    row = connection.execute("SELECT check_out FROM third_party_checkins").fetchone()
    assert row[0] is None
    connection.close()

    monkeypatch.setattr("CheckIn_SindCON.app.current_datetime", lambda: datetime(2026, 8, 10, 17, 3))
    response = client.post(
        "/facial-check-in",
        json={"guest_id": guest_result["guest"]["id"], "confidence": 0.94},
    )
    assert response.status_code == 201
    data = response.get_json()
    assert data["ok"] is True
    assert data["action"] == "check_out"
    assert data["message"] == "Check-Out facial registrado."

    connection = sqlite3.connect(db_path)
    row = connection.execute("SELECT check_out, observation FROM third_party_checkins").fetchone()
    assert row[0]
    assert "Check-out liberado por reconhecimento facial" in row[1]
    connection.close()
