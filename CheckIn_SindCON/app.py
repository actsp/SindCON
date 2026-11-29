import os
import sqlite3
import sys
import os
from uuid import uuid4
from contextlib import closing
from datetime import datetime
from math import ceil
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover - dependency is installed in production
    psycopg = None
    dict_row = None

from flask import Flask, current_app, flash, jsonify, redirect, render_template, request, send_file, url_for
import cv2
import numpy as np

BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.security import protect_text, unprotect_text
from app.privacy import facial_lgpd_pdf
from app.third_parties.guest_checkin.ACT_rec import comparar_descritores_faciais
from app.third_parties.guest_checkin import ACT_rec

DEFAULT_DATABASE = BASE_DIR / "instance" / "sindcon.db"
DEFAULT_GUEST_CHECKIN_DATABASE = None
APP_TIMEZONE = ZoneInfo(os.getenv("APP_TIMEZONE", "America/Sao_Paulo"))
TIME_PUNCH_TOLERANCE_MINUTES = 5


class DatabaseUnavailable(RuntimeError):
    pass


def create_app(database_path=None, guest_db_path=None):
    app = Flask(__name__)
    app.secret_key = os.getenv("CHECKIN_SECRET_KEY", os.getenv("SECRET_KEY", "checkin-dev-secret"))
    configured_url = configured_database_url()
    app.config["DATABASE_PATH"] = (
        "DATABASE_URL (PostgreSQL/Supabase)"
        if configured_url and is_postgres_url(configured_url)
        else str(resolve_database_path(database_path))
    )
    app.config["GUEST_CHECKIN_AUTH_TOKEN"] = os.getenv("GUEST_CHECKIN_AUTH_TOKEN", os.getenv("AUTH_TOKEN", "local-dev-token"))

    @app.get("/")
    def index():
        email = (request.args.get("email") or "").strip()
        cpf = (request.args.get("cpf") or "").strip()
        qr_scan_status = (request.args.get("qr_scan") or "").strip()
        database_error = None
        worker = None
        open_checkin = None
        completed_today = []
        not_found = False
        try:
            worker = find_worker(email, cpf) if email and cpf else None
            open_checkin = find_open_checkin(worker["id"]) if worker else None
            completed_today = find_today_completed_checkins(worker["id"]) if worker else []
            not_found = bool(email and cpf and not worker)
        except DatabaseUnavailable as exc:
            database_error = str(exc)
        return render_template(
            "index.html",
            email=email,
            cpf=cpf,
            worker=worker,
            open_checkin=open_checkin,
            completed_today=completed_today,
            not_found=not_found,
            database_error=database_error,
            database_path=app.config["DATABASE_PATH"],
            qr_scan_status=qr_scan_status,
        )

    @app.get("/cadastro-facial")
    def facial_register_page():
        return render_template(
            "facial_register.html",
            prestador_id=(request.args.get("id") or request.args.get("prestador_id") or "").strip(),
            nome=(request.args.get("nome") or "").strip(),
            email=(request.args.get("email") or "").strip(),
            cpf=(request.args.get("cpf") or "").strip(),
        )

    @app.get("/termo-lgpd-facial.pdf")
    def facial_consent_pdf():
        return send_file(
            facial_lgpd_pdf(),
            mimetype="application/pdf",
            as_attachment=False,
            download_name="termo-lgpd-cadastro-facial-sindcon.pdf",
        )

    @app.post("/facial-register")
    def facial_register():
        payload = request.get_json(silent=True) or {}
        try:
            result = upsert_facial_guest(payload)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except (DatabaseUnavailable, RuntimeError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 500
        except Exception as exc:
            current_app.logger.exception("Falha interna ao cadastrar facial")
            return jsonify({
                "ok": False,
                "error": (
                    "Falha interna ao salvar o cadastro facial. "
                    f"Detalhe tecnico: {type(exc).__name__}: {exc}"
                ),
            }), 500
        return jsonify({"ok": True, **result}), 201 if result.get("created") else 200

    @app.post("/check-in")
    def check_in():
        try:
            worker = find_worker(request.form.get("email"), request.form.get("cpf"))
        except DatabaseUnavailable as exc:
            flash(str(exc), "danger")
            return redirect(url_for("index"))
        if not worker:
            flash("Prestador nao encontrado para o e-mail e CPF informados.", "danger")
            return redirect(url_for("index"))
        created, message = register_worker_checkin(worker)
        if not created:
            flash(message, "warning")
            return redirect(url_for("index", email=worker["email"], cpf=worker["cpf"]))
        flash("Check-In registrado.", "success")
        return redirect(url_for("index", email=worker["email"], cpf=worker["cpf"]))

    @app.post("/check-out")
    def check_out():
        try:
            worker = find_worker(request.form.get("email"), request.form.get("cpf"))
        except DatabaseUnavailable as exc:
            flash(str(exc), "danger")
            return redirect(url_for("index"))
        if not worker:
            flash("Prestador nao encontrado para o e-mail e CPF informados.", "danger")
            return redirect(url_for("index"))
        open_checkin = find_open_checkin(worker["id"])
        if not open_checkin:
            flash("Nao existe Check-In aberto para este prestador.", "warning")
            return redirect(url_for("index", email=worker["email"], cpf=worker["cpf"]))
        now_dt = current_datetime()
        now = format_datetime(now_dt)
        observation = merge_observations(
            open_checkin.get("observation"),
            tolerance_observation(worker["exit_time"], now_dt),
        )
        with closing(get_connection()) as connection:
            connection.execute(
                """
                UPDATE third_party_checkins
                SET check_out = ?, updated_at = ?, observation = ?
                WHERE id = ?
                """,
                (now, now, observation, open_checkin["id"]),
            )
            connection.commit()
        flash("Check-Out registrado.", "success")
        return redirect(url_for("index", email=worker["email"], cpf=worker["cpf"]))

    @app.post("/qrcode-scan")
    def scan_qrcode():
        upload = request.files.get("qrcode_image")
        if not upload or not upload.filename:
            flash("Nenhuma imagem de QR Code foi enviada.", "warning")
            return redirect(url_for("index"))
        try:
            qr_text = decode_qrcode_image(upload.read())
            qr_data = parse_qrcode_vcard(qr_text)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("index"))

        flash("QR Code reconhecido. Prestador consultado automaticamente.", "success")
        return redirect(url_for("index", email=qr_data["email"], cpf=qr_data["cpf"], qr_scan="success"))

    @app.get("/facial-guests")
    def facial_guests():
        try:
            guests = load_facial_guests()
        except DatabaseUnavailable as exc:
            return jsonify({"ok": False, "error": str(exc)}), 503
        except Exception:
            app.logger.exception("Falha ao carregar a base facial")
            return jsonify({
                "ok": False,
                "error": "Falha interna ao consultar a base facial. Verifique os logs do Render e as migrations.",
            }), 500
        return jsonify({"guests": guests, "guestCount": len(guests)})

    @app.post("/facial-match")
    def facial_match():
        payload = request.get_json(silent=True) or {}
        descriptor = payload.get("descriptor") or []
        registered_descriptors = payload.get("registeredDescriptors") or []
        threshold = float(payload.get("threshold") or 0.62)
        try:
            match = comparar_descritores_faciais(descriptor, registered_descriptors, threshold)
        except (TypeError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"match": match})

    @app.post("/facial-check-in")
    def facial_check_in():
        payload = request.get_json(silent=True) or {}
        guest_id = str(payload.get("guest_id") or "").strip()
        confidence = float(payload.get("confidence") or 0)
        if not guest_id:
            return jsonify({"error": "Convidado facial nao informado."}), 400

        guest = find_facial_guest_by_id(guest_id)
        if not guest:
            register_facial_access(None, "not_found", confidence)
            return jsonify({"error": "Rosto reconhecido, mas convidado nao encontrado na base facial."}), 404

        try:
            worker = find_worker(guest.get("email"), guest.get("cpf"))
        except DatabaseUnavailable as exc:
            return jsonify({"error": str(exc)}), 503
        if not worker:
            register_facial_access(guest_id, "not_found", confidence)
            return jsonify({
                "error": "Convidado facial reconhecido, mas sem prestador correspondente em Terceiros.",
                "guest": public_facial_guest(guest),
            }), 404

        register_facial_access(guest_id, "allowed", confidence)
        result = register_worker_facial_access(worker, confidence)
        status = 201 if result["action"] in {"check_in", "check_out"} else 200
        return jsonify({
            "ok": result["ok"],
            "action": result["action"],
            "message": result["message"],
            "worker": worker,
            "guest": public_facial_guest(guest),
        }), status

    return app


def resolve_database_path(database_path=None):
    raw_value = database_path or os.getenv("CHECKIN_DATABASE_PATH") or DEFAULT_DATABASE
    cleaned = str(raw_value).strip().strip('"').strip("'")
    if is_placeholder_database_path(cleaned):
        cleaned = str(DEFAULT_DATABASE)
    path = Path(cleaned).expanduser()
    if not path.is_absolute():
        path = BASE_DIR / path
    return path.resolve()


def is_placeholder_database_path(value):
    normalized = str(value or "").replace("/", "\\").lower()
    return "\\caminho\\para\\" in normalized or normalized.startswith("caminho\\para\\")


def get_connection():
    configured_url = configured_database_url()
    if configured_url and is_postgres_url(configured_url):
        if psycopg is None:
            raise DatabaseUnavailable(
                "A dependencia psycopg nao esta instalada. Reinstale requirements.txt antes de iniciar o CheckIn."
            )
        try:
            return PostgresConnection(normalize_postgres_url(configured_url))
        except Exception as exc:
            raise DatabaseUnavailable(
                "Nao foi possivel conectar ao PostgreSQL/Supabase configurado em DATABASE_URL. "
                "Confira a Session pooler IPv4, usuario, senha, banco e porta."
            ) from exc

    if os.getenv("FLASK_ENV", "").lower() == "production":
        raise DatabaseUnavailable(
            "DATABASE_URL nao foi configurada no ambiente de producao. "
            "Informe a conexao PostgreSQL do Supabase no Render; o CheckIn nao usa sindcon.db em producao."
        )

    path = Path(create_app_context_database_path())
    if not path.parent.exists():
        raise DatabaseUnavailable(
            f"Banco nao encontrado. A pasta nao existe: {path.parent}. "
            "Corrija CHECKIN_DATABASE_PATH ou use o banco instance\\sindcon.db do SindCON_ERP."
        )
    if not path.exists():
        raise DatabaseUnavailable(
            f"Banco nao encontrado: {path}. Execute primeiro o SindCON_ERP e rode as migrations com "
            ".\\.venv\\Scripts\\python.exe -m flask --app app.py db upgrade."
        )
    try:
        connection = sqlite3.connect(str(path))
    except sqlite3.OperationalError as exc:
        raise DatabaseUnavailable(
            f"Nao foi possivel abrir o banco: {path}. Verifique se o caminho existe e se voce tem permissao de acesso."
        ) from exc
    connection.row_factory = sqlite3.Row
    ensure_required_tables(connection, path)
    return connection


def ensure_required_tables(connection, path):
    required = {"third_party_workers", "third_party_checkins"}
    if isinstance(connection, PostgresConnection):
        rows = connection.execute(
            """
            SELECT table_name AS name
            FROM information_schema.tables
            WHERE table_schema = ?
              AND table_name IN (?, ?, ?, ?)
            """,
            ("public", "third_party_workers", "third_party_checkins", "facial_guests", "facial_access_logs"),
        ).fetchall()
        required.update({"facial_guests", "facial_access_logs"})
    else:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name IN (?, ?)",
            tuple(required),
        ).fetchall()
    found = {row["name"] for row in rows}
    missing = sorted(required - found)
    if missing:
        raise DatabaseUnavailable(
            f"O banco {path} nao possui as tabelas necessarias: {', '.join(missing)}. "
            "Abra o SindCON_ERP e rode .\\.venv\\Scripts\\python.exe -m flask --app app.py db upgrade."
        )
    if not isinstance(connection, PostgresConnection):
        ensure_checkin_observation_column(connection)
        ensure_facial_tables(connection)


class PostgresConnection:
    """Small compatibility wrapper for the CheckIn module's SQLite-style API."""

    def __init__(self, url):
        self._connection = psycopg.connect(url, row_factory=dict_row)

    def execute(self, query, params=()):
        # The legacy CheckIn queries use SQLite's positional '?' placeholders.
        return self._connection.execute(str(query).replace("?", "%s"), params or ())

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


def configured_database_url():
    return (os.getenv("CHECKIN_DATABASE_URL") or os.getenv("DATABASE_URL") or "").strip()


def is_postgres_url(value):
    normalized = str(value or "").lower()
    return normalized.startswith(("postgres://", "postgresql://", "postgresql+psycopg://"))


def normalize_postgres_url(value):
    normalized = str(value).strip()
    if normalized.startswith("postgresql+psycopg://"):
        return "postgresql://" + normalized.split("://", 1)[1]
    if normalized.startswith("postgres://"):
        return "postgresql://" + normalized.split("://", 1)[1]
    return normalized


def ensure_checkin_observation_column(connection):
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(third_party_checkins)").fetchall()}
    if "observation" not in columns:
        connection.execute("ALTER TABLE third_party_checkins ADD COLUMN observation TEXT")
        connection.commit()


def ensure_facial_tables(connection):
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS facial_guests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            updated_at TEXT,
            condominium_id INTEGER,
            public_id TEXT NOT NULL UNIQUE,
            worker_id INTEGER,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            cpf TEXT NOT NULL,
            photo_protected TEXT NOT NULL,
            consent_accepted INTEGER NOT NULL DEFAULT 0,
            consent_version TEXT NOT NULL DEFAULT 'LGPD-FACIAL-1.0',
            consent_ip_address TEXT,
            consent_user_agent TEXT,
            active INTEGER NOT NULL DEFAULT 1,
            deleted_at TEXT
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS facial_access_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            updated_at TEXT,
            condominium_id INTEGER,
            facial_guest_id INTEGER,
            status TEXT NOT NULL,
            confidence NUMERIC DEFAULT 0,
            source TEXT NOT NULL DEFAULT 'facial',
            ip_address TEXT,
            user_agent TEXT
        )
        """
    )
    connection.commit()


def create_app_context_database_path():
    from flask import current_app

    return current_app.config["DATABASE_PATH"]


def current_datetime():
    return datetime.now(APP_TIMEZONE).replace(tzinfo=None)


def format_datetime(value):
    return value.isoformat(sep=" ", timespec="seconds")


def local_now():
    return format_datetime(current_datetime())


def parse_scheduled_time(value):
    if not value:
        return None
    try:
        return datetime.strptime(str(value)[:5], "%H:%M").time()
    except ValueError:
        return None


def minutes_outside_tolerance(scheduled_time, actual_dt):
    scheduled = parse_scheduled_time(scheduled_time)
    if not scheduled:
        return 0
    scheduled_dt = actual_dt.replace(
        hour=scheduled.hour,
        minute=scheduled.minute,
        second=0,
        microsecond=0,
    )
    difference = abs((actual_dt - scheduled_dt).total_seconds()) / 60
    return max(0, int(ceil(difference - TIME_PUNCH_TOLERANCE_MINUTES)))


def tolerance_observation(scheduled_time, actual_dt):
    minutes = minutes_outside_tolerance(scheduled_time, actual_dt)
    if minutes <= 0:
        return None
    return f"Registro fora da tolerancia com erro de {minutes} minutos"


def is_within_tolerance(scheduled_time, actual_dt):
    scheduled = parse_scheduled_time(scheduled_time)
    if not scheduled:
        return False
    return minutes_outside_tolerance(scheduled_time, actual_dt) <= 0


def merge_observations(*values):
    observations = [str(value).strip() for value in values if str(value or "").strip()]
    return " | ".join(observations) or None


def register_worker_facial_access(worker, confidence):
    open_checkin = find_open_checkin(worker["id"])
    if open_checkin:
        return register_worker_facial_checkout(worker, open_checkin, confidence)

    created, message = register_worker_checkin(
        worker,
        source="CheckIn_SindCON_Facial",
        observation=f"Check-in liberado por reconhecimento facial. Confianca {confidence:.2f}.",
    )
    return {
        "ok": created,
        "action": "check_in" if created else "already_open",
        "message": message,
    }


def register_worker_facial_checkout(worker, open_checkin, confidence):
    now_dt = current_datetime()
    scheduled_exit = worker.get("exit_time")
    if not is_within_tolerance(scheduled_exit, now_dt):
        scheduled_label = str(scheduled_exit or "").strip() or "nao cadastrada"
        return {
            "ok": False,
            "action": "already_open",
            "message": (
                "Check-In ja esta aberto para este prestador. "
                f"Check-Out facial permitido somente proximo ao horario de saida cadastrado ({scheduled_label}), "
                f"com tolerancia de {TIME_PUNCH_TOLERANCE_MINUTES} minutos."
            ),
        }

    now = format_datetime(now_dt)
    observation = merge_observations(
        open_checkin.get("observation"),
        f"Check-out liberado por reconhecimento facial. Confianca {confidence:.2f}.",
    )
    with closing(get_connection()) as connection:
        connection.execute(
            """
            UPDATE third_party_checkins
            SET check_out = ?, updated_at = ?, observation = ?
            WHERE id = ?
            """,
            (now, now, observation, open_checkin["id"]),
        )
        connection.commit()
    return {
        "ok": True,
        "action": "check_out",
        "message": "Check-Out facial registrado.",
    }


def register_worker_checkin(worker, source="CheckIn_SindCON", observation=None):
    if find_open_checkin(worker["id"]):
        return False, "Ja existe Check-In aberto para este prestador."
    now_dt = current_datetime()
    now = format_datetime(now_dt)
    final_observation = merge_observations(
        observation,
        tolerance_observation(worker["entry_time"], now_dt),
    )
    with closing(get_connection()) as connection:
        connection.execute(
            """
            INSERT INTO third_party_checkins (
                created_at,
                updated_at,
                condominium_id,
                worker_id,
                check_in,
                check_out,
                source,
                observation
            )
            VALUES (?, ?, ?, ?, ?, NULL, ?, ?)
            """,
            (
                now,
                now,
                worker["condominium_id"],
                worker["id"],
                now,
                source,
                final_observation,
            ),
        )
        connection.commit()
    return True, "Check-In registrado."


def decode_qrcode_image(raw_bytes):
    if not raw_bytes:
        raise ValueError("Imagem de QR Code vazia.")
    image_array = np.frombuffer(raw_bytes, dtype=np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Nao foi possivel abrir a imagem enviada.")
    decoded_text = decode_qrcode_from_candidates(image)
    if not decoded_text:
        raise ValueError(
            "Nao foi possivel identificar um QR Code nesta imagem. "
            "Tente fotografar somente o QR Code, com boa luz, sem reflexo e mantendo o celular paralelo ao papel/tela."
        )
    return decoded_text


def decode_qrcode_from_candidates(image):
    detector = cv2.QRCodeDetector()
    for candidate in qrcode_image_candidates(image):
        decoded_text = detect_qrcode_text(detector, candidate)
        if decoded_text:
            return decoded_text
    return None


def detect_qrcode_text(detector, image):
    decoded_text, _points, _straight_qrcode = detector.detectAndDecode(image)
    if decoded_text:
        return decoded_text
    ok, decoded_values, _points, _straight_qrcodes = detector.detectAndDecodeMulti(image)
    if ok:
        for value in decoded_values:
            if value:
                return value
    return None


def qrcode_image_candidates(image):
    normalized = normalize_image_size(image)
    for rotated in image_rotations(normalized):
        yield rotated
        gray = cv2.cvtColor(rotated, cv2.COLOR_BGR2GRAY)
        yield gray
        yield cv2.equalizeHist(gray)
        blurred = cv2.GaussianBlur(gray, (3, 3), 0)
        yield cv2.adaptiveThreshold(
            blurred,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            41,
            7,
        )
        _threshold, otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        yield otsu
        yield cv2.bitwise_not(otsu)


def normalize_image_size(image):
    height, width = image.shape[:2]
    longest_side = max(width, height)
    if longest_side < 1400:
        scale = 1400 / longest_side
    elif longest_side > 2600:
        scale = 2600 / longest_side
    else:
        scale = 1
    if scale == 1:
        return image
    interpolation = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
    return cv2.resize(image, None, fx=scale, fy=scale, interpolation=interpolation)


def image_rotations(image):
    yield image
    yield cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
    yield cv2.rotate(image, cv2.ROTATE_180)
    yield cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)


def parse_qrcode_vcard(raw_value):
    data = {}
    for line in str(raw_value or "").splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.split(";", 1)[0].strip().upper()
        value = value.strip()
        if key == "EMAIL":
            data["email"] = value
        elif key == "NOTE":
            data["cpf"] = value
    if not data.get("email") or not data.get("cpf"):
        raise ValueError("QR Code lido, mas sem e-mail e CPF do prestador.")
    return data


def normalize_email(value):
    return str(value or "").strip().lower()


def normalize_cpf(value):
    return str(value or "").strip()


def normalize_cpf_digits(value):
    return "".join(character for character in str(value or "") if character.isdigit())


def find_worker(email, cpf):
    email = normalize_email(email)
    cpf_digits = normalize_cpf_digits(cpf)
    if not email or not cpf_digits:
        return None
    with closing(get_connection()) as connection:
        row = connection.execute(
            """
            SELECT
                id,
                condominium_id,
                worker_code,
                provider_name,
                cpf,
                email,
                entry_time,
                exit_time,
                service_type
            FROM third_party_workers
            WHERE lower(email) = ?
              AND replace(replace(replace(replace(cpf, '.', ''), '-', ''), ' ', ''), '/', '') = ?
            LIMIT 1
            """,
            (email, cpf_digits),
        ).fetchone()
    if not row:
        return None
    worker = dict(row)
    # psycopg returns PostgreSQL TIME values as datetime.time objects, while
    # the browser response must contain JSON-compatible strings.
    for field in ("entry_time", "exit_time"):
        value = worker.get(field)
        if value is not None and hasattr(value, "isoformat"):
            worker[field] = value.isoformat()
    return worker


def upsert_facial_guest(payload):
    name = ACT_rec._validar_nome(payload.get("nome") or payload.get("name") or "")
    email = ACT_rec._validar_email(payload.get("email") or "")
    cpf = ACT_rec.normalizar_cpf(payload.get("cpf") or "")
    photo = payload.get("foto_base64") or payload.get("photo") or ""
    ACT_rec._validar_foto_base64(photo)
    if not (payload.get("consent_accepted") or payload.get("consentAccepted")):
        raise ValueError("Aceite o termo LGPD de cadastro facial antes de salvar a foto.")

    worker = find_worker(email, cpf)
    condominium_id = worker["condominium_id"] if worker else 1
    now = local_now()
    with closing(get_connection()) as connection:
        row = connection.execute(
            """
            SELECT id, public_id, created_at
            FROM facial_guests
            WHERE condominium_id = ? AND cpf = ?
            LIMIT 1
            """,
            (condominium_id, cpf),
        ).fetchone()
        created = row is None
        public_id = row["public_id"] if row else str(uuid4())
        if row:
            connection.execute(
                """
                UPDATE facial_guests
                SET updated_at = ?, worker_id = ?, name = ?, email = ?, cpf = ?, photo_protected = ?,
                    consent_accepted = TRUE, consent_version = ?, consent_ip_address = ?,
                    consent_user_agent = ?, active = TRUE, deleted_at = NULL
                WHERE id = ?
                """,
                (
                    now,
                    worker["id"] if worker else None,
                    name,
                    email,
                    cpf,
                    protect_text(photo),
                    "LGPD-FACIAL-1.0",
                    request.remote_addr,
                    str(request.user_agent)[:255],
                    row["id"],
                ),
            )
        else:
            connection.execute(
                """
                INSERT INTO facial_guests (
                    created_at, updated_at, condominium_id, public_id, worker_id, name, email, cpf,
                    photo_protected, consent_accepted, consent_version, consent_ip_address,
                    consent_user_agent, active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, TRUE, ?, ?, ?, TRUE)
                """,
                (
                    now,
                    now,
                    condominium_id,
                    public_id,
                    worker["id"] if worker else None,
                    name,
                    email,
                    cpf,
                    protect_text(photo),
                    "LGPD-FACIAL-1.0",
                    request.remote_addr,
                    str(request.user_agent)[:255],
                ),
            )
        connection.commit()
    return {"guest": find_facial_guest_by_id(public_id), "created": created}


def load_facial_guests():
    with closing(get_connection()) as connection:
        rows = connection.execute(
            """
            SELECT public_id, worker_id, name, email, cpf, photo_protected, consent_accepted, consent_version, created_at, updated_at
            FROM facial_guests
            WHERE active = TRUE AND deleted_at IS NULL
            ORDER BY name, id
            """
        ).fetchall()
    return [public_facial_guest(dict(row)) for row in rows]


def find_facial_guest_by_id(guest_id):
    with closing(get_connection()) as connection:
        row = connection.execute(
            """
            SELECT public_id, worker_id, name, email, cpf, photo_protected, consent_accepted, consent_version, created_at, updated_at
            FROM facial_guests
            WHERE public_id = ? AND active = TRUE AND deleted_at IS NULL
            LIMIT 1
            """,
            (str(guest_id),),
        ).fetchone()
    return public_facial_guest(dict(row)) if row else None


def public_facial_guest(guest):
    photo_error = None
    protected_photo = guest.get("photo_protected") or guest.get("photo") or ""
    try:
        photo = unprotect_text(protected_photo)
    except Exception:
        current_app.logger.exception(
            "Nao foi possivel descriptografar a foto facial do convidado %s. "
            "Verifique se FACIAL_DATA_KEY e a mesma usada no cadastro.",
            guest.get("public_id") or guest.get("id"),
        )
        photo = ""
        photo_error = (
            "Nao foi possivel descriptografar uma foto facial. "
            "Confirme se FACIAL_DATA_KEY no Render e a mesma usada no cadastro ou recadastre a foto."
        )
    return {
        "id": guest.get("public_id") or guest.get("id"),
        "name": guest.get("name"),
        "email": guest.get("email"),
        "cpf": guest.get("cpf"),
        "worker_id": guest.get("worker_id"),
        "photo": photo,
        "photoError": photo_error,
        "consentAccepted": bool(guest.get("consent_accepted")),
        "consentVersion": guest.get("consent_version"),
        "createdAt": guest.get("createdAt"),
        "updatedAt": guest.get("updatedAt"),
    }


def register_facial_access(guest_id, status, confidence):
    try:
        with closing(get_connection()) as connection:
            row = connection.execute(
                "SELECT id, condominium_id FROM facial_guests WHERE public_id = ? LIMIT 1",
                (str(guest_id),),
            ).fetchone() if guest_id else None
            now = local_now()
            connection.execute(
                """
                INSERT INTO facial_access_logs (
                    created_at, updated_at, condominium_id, facial_guest_id, status, confidence, source, ip_address, user_agent
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    now,
                    row["condominium_id"] if row else None,
                    row["id"] if row else None,
                    status,
                    confidence,
                    "CheckIn_SindCON",
                    request.remote_addr,
                    str(request.user_agent)[:255],
                ),
            )
            connection.commit()
    except Exception:
        return None
    return True


def create_app_context_guest_token():
    from flask import current_app

    return current_app.config["GUEST_CHECKIN_AUTH_TOKEN"]


def find_open_checkin(worker_id):
    with closing(get_connection()) as connection:
        row = connection.execute(
            """
            SELECT id, check_in, check_out, observation
            FROM third_party_checkins
            WHERE worker_id = ?
              AND check_out IS NULL
            ORDER BY check_in DESC, id DESC
            LIMIT 1
            """,
            (worker_id,),
        ).fetchone()
    return dict(row) if row else None


def find_today_completed_checkins(worker_id):
    today = datetime.now(APP_TIMEZONE).date().isoformat()
    with closing(get_connection()) as connection:
        rows = connection.execute(
            """
            SELECT id, check_in, check_out, observation
            FROM third_party_checkins
            WHERE worker_id = ?
              AND date(check_in) = ?
              AND check_out IS NOT NULL
            ORDER BY check_in DESC, id DESC
            """,
            (worker_id, today),
        ).fetchall()
    return [dict(row) for row in rows]


app = create_app()


if __name__ == "__main__":
    debug_enabled = os.getenv("CHECKIN_DEBUG", "1") == "1"
    ssl_cert = os.getenv("CHECKIN_SSL_CERT")
    ssl_key = os.getenv("CHECKIN_SSL_KEY")
    if ssl_cert and ssl_key:
        ssl_context = (ssl_cert, ssl_key)
    else:
        ssl_context = "adhoc" if os.getenv("CHECKIN_HTTPS", "0") == "1" else None
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("CHECKIN_PORT", "5050")),
        debug=debug_enabled,
        use_reloader=False,
        ssl_context=ssl_context,
    )
