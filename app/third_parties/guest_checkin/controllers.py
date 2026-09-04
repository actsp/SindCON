from __future__ import annotations

from functools import wraps

from flask import jsonify, render_template, request, send_file, url_for

from ...extensions import csrf
from ...privacy import facial_lgpd_pdf
from .services import guest_checkin_service


def _json_payload():
    return request.get_json(silent=True) or request.form.to_dict()


def _bearer_token():
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header.split(" ", 1)[1].strip()
    payload = _json_payload()
    return (
        request.headers.get("X-Portaria-Token")
        or payload.get("token")
        or request.args.get("token")
        or ""
    )


def _json_error(message, status_code=400):
    response = jsonify({"ok": False, "error": message})
    response.status_code = status_code
    return response


def _is_guest_checkin_path(path):
    return path.startswith("/terceiros/convidados") or path.startswith("/terceiros/portaria")


def _allowed_origin(origin):
    if not origin:
        return ""
    try:
        from urllib.parse import urlparse

        parsed = urlparse(origin)
        hostname = parsed.hostname or ""
        if hostname in {"localhost", "127.0.0.1"}:
            return origin
        if hostname.startswith("192.168.") or hostname.startswith("10.") or hostname.startswith("172."):
            return origin
    except ValueError:
        return ""
    return ""


def handle_guest_errors(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        try:
            return view(*args, **kwargs)
        except PermissionError as exc:
            return _json_error(str(exc), 401)
        except ValueError as exc:
            return _json_error(str(exc), 400)
        except RuntimeError as exc:
            return _json_error(str(exc), 500)

    return wrapper


def register_guest_checkin_routes(third_parties_bp):
    @third_parties_bp.after_request
    def add_guest_checkin_cors_headers(response):
        if _is_guest_checkin_path(request.path):
            origin = _allowed_origin(request.headers.get("Origin"))
            if origin:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-Portaria-Token"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return response

    @third_parties_bp.get("/convidados/cadastro")
    def cadastro_convidado_facial():
        return render_template(
            "third_parties/guest_registration.html",
            register_url=url_for("third_parties.cadastrar_convidado"),
        )

    @third_parties_bp.get("/convidados/cadastrar")
    def cadastrar_convidado_form():
        return cadastro_convidado_facial()

    @third_parties_bp.get("/convidados/termo-lgpd-facial.pdf")
    def termo_lgpd_facial():
        return send_file(
            facial_lgpd_pdf(),
            mimetype="application/pdf",
            as_attachment=False,
            download_name="termo-lgpd-cadastro-facial-sindcon.pdf",
        )

    @third_parties_bp.post("/convidados/cadastrar")
    @csrf.exempt
    @handle_guest_errors
    def cadastrar_convidado():
        result = guest_checkin_service().cadastrar_convidado(_json_payload())
        return jsonify({"ok": True, **result}), 201 if result.get("created") else 200

    @third_parties_bp.post("/portaria/login")
    @csrf.exempt
    @handle_guest_errors
    def login_portaria():
        session = guest_checkin_service().login_portaria((_json_payload().get("senha") or _json_payload().get("password") or ""))
        if not session.authenticated:
            return _json_error("Senha invalida.", 401)
        return jsonify({"ok": True, "token": session.token, "authenticated": True})

    @third_parties_bp.get("/portaria")
    @handle_guest_errors
    def carregar_portaria():
        return jsonify({"ok": True, **guest_checkin_service().carregar_portaria(_bearer_token())})

    @third_parties_bp.get("/convidados")
    @handle_guest_errors
    def listar_convidados():
        return jsonify({"ok": True, "guests": guest_checkin_service().listar_convidados(_bearer_token())})

    @third_parties_bp.post("/portaria/acessos")
    @csrf.exempt
    @handle_guest_errors
    def registrar_acesso():
        return jsonify({"ok": True, **guest_checkin_service().registrar_acesso(_bearer_token(), _json_payload())}), 201

    @third_parties_bp.post("/portaria/reset")
    @csrf.exempt
    @handle_guest_errors
    def resetar_bases():
        return jsonify(guest_checkin_service().resetar_bases(_bearer_token()))

    @third_parties_bp.post("/portaria/comparar-facial")
    @csrf.exempt
    @handle_guest_errors
    def comparar_facial():
        result = guest_checkin_service().comparar_descritores(_json_payload())
        return jsonify({"ok": True, "match": result})
