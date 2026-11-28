from __future__ import annotations

from functools import wraps

from flask import Blueprint, jsonify, render_template, request

from .contas_fundos_db import save_grupos_saldo
from .service import OcrError, analyze_document, load_recognition_targets, save_recognition_config, target_to_dict


def identity_decorator(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        return view(*args, **kwargs)

    return wrapper


def create_leitor_ocr_blueprint(*, login_required_decorator=None, template_name="leitor_ocr/index.html"):
    leitor_ocr_bp = Blueprint("leitor_ocr", __name__, template_folder="../templates", static_folder="../static")
    protect = login_required_decorator or identity_decorator

    def current_configurations():
        return [target_to_dict(target) for target in load_recognition_targets()]

    @leitor_ocr_bp.get("/")
    @protect
    def index():
        return render_template(template_name, configuracoes=current_configurations())

    @leitor_ocr_bp.post("/")
    @protect
    def upload():
        uploaded = request.files.get("documento")
        if not uploaded or not uploaded.filename:
            return render_template(template_name, error="Envie um PDF ou imagem.", configuracoes=current_configurations())
        try:
            result = analyze_document(
                uploaded.read(),
                uploaded.filename,
                improve_with_ai=request.form.get("melhorar_openai") == "1",
            )
        except OcrError as exc:
            return render_template(template_name, error=str(exc), configuracoes=current_configurations())

        saved_count = save_grupos_saldo(result.filename, result.grupos_saldo)
        success = ""
        if saved_count:
            success = f"{saved_count} grupo(s) de saldo salvo(s) em Contas_e_Fundos.db."
        elif result.grupos_saldo:
            success = "Grupos de saldo ja estavam salvos em Contas_e_Fundos.db; nenhum item duplicado foi criado."
        return render_template(
            template_name,
            result=result,
            configuracoes=result.configuracoes_variaveis,
            success=success,
        )

    @leitor_ocr_bp.post("/configuracao")
    @protect
    def upload_config():
        uploaded = request.files.get("config_csv")
        if not uploaded or not uploaded.filename:
            return render_template(
                template_name,
                error="Envie o arquivo leitor_ocr_variaveis.csv.",
                configuracoes=current_configurations(),
            )
        if not uploaded.filename.lower().endswith(".csv"):
            return render_template(
                template_name,
                error="Formato invalido. Envie um arquivo .csv.",
                configuracoes=current_configurations(),
            )
        try:
            count, path = save_recognition_config(uploaded.read())
        except (OcrError, UnicodeDecodeError) as exc:
            return render_template(template_name, error=str(exc), configuracoes=current_configurations())
        return render_template(
            template_name,
            success=f"CSV atualizado em {path.name} com {count} variavel(is).",
            configuracoes=current_configurations(),
        )

    @leitor_ocr_bp.post("/api/analisar")
    @protect
    def analyze_api():
        uploaded = request.files.get("documento")
        if not uploaded or not uploaded.filename:
            return jsonify({"error": "Envie um PDF ou imagem."}), 400
        try:
            improve = request.form.get("melhorar_openai") == "1" or request.args.get("melhorar_openai") == "1"
            result = analyze_document(uploaded.read(), uploaded.filename, improve_with_ai=improve)
        except OcrError as exc:
            return jsonify({"error": str(exc)}), 400
        payload = result.to_dict()
        payload["grupos_saldo_salvos"] = save_grupos_saldo(result.filename, result.grupos_saldo)
        return jsonify(payload)

    return leitor_ocr_bp
