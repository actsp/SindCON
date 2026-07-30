from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required

from .contas_fundos_db import save_grupos_saldo
from .service import OcrError, analyze_document, load_recognition_targets, save_recognition_config, target_to_dict

leitor_ocr_bp = Blueprint("leitor_ocr", __name__, template_folder="../templates")


@leitor_ocr_bp.get("/")
@login_required
def index():
    configuracoes = [target_to_dict(target) for target in load_recognition_targets()]
    return render_template("leitor_ocr/index.html", configuracoes=configuracoes)


@leitor_ocr_bp.post("/")
@login_required
def upload():
    uploaded = request.files.get("documento")
    if not uploaded or not uploaded.filename:
        configuracoes = [target_to_dict(target) for target in load_recognition_targets()]
        return render_template("leitor_ocr/index.html", error="Envie um PDF ou imagem.", configuracoes=configuracoes)
    try:
        result = analyze_document(
            uploaded.read(),
            uploaded.filename,
            improve_with_ai=request.form.get("melhorar_openai") == "1",
        )
    except OcrError as exc:
        configuracoes = [target_to_dict(target) for target in load_recognition_targets()]
        return render_template("leitor_ocr/index.html", error=str(exc), configuracoes=configuracoes)
    saved_count = save_grupos_saldo(result.filename, result.grupos_saldo)
    success = ""
    if saved_count:
        success = f"{saved_count} grupo(s) de saldo salvo(s) em Contas_e_Fundos.db."
    elif result.grupos_saldo:
        success = "Grupos de saldo ja estavam salvos em Contas_e_Fundos.db; nenhum item duplicado foi criado."
    return render_template(
        "leitor_ocr/index.html",
        result=result,
        configuracoes=result.configuracoes_variaveis,
        success=success,
    )


@leitor_ocr_bp.post("/configuracao")
@login_required
def upload_config():
    uploaded = request.files.get("config_csv")
    if not uploaded or not uploaded.filename:
        configuracoes = [target_to_dict(target) for target in load_recognition_targets()]
        return render_template(
            "leitor_ocr/index.html",
            error="Envie o arquivo leitor_ocr_variaveis.csv.",
            configuracoes=configuracoes,
        )
    if not uploaded.filename.lower().endswith(".csv"):
        configuracoes = [target_to_dict(target) for target in load_recognition_targets()]
        return render_template(
            "leitor_ocr/index.html",
            error="Formato invalido. Envie um arquivo .csv.",
            configuracoes=configuracoes,
        )
    try:
        count, path = save_recognition_config(uploaded.read())
    except (OcrError, UnicodeDecodeError) as exc:
        configuracoes = [target_to_dict(target) for target in load_recognition_targets()]
        return render_template("leitor_ocr/index.html", error=str(exc), configuracoes=configuracoes)
    configuracoes = [target_to_dict(target) for target in load_recognition_targets()]
    return render_template(
        "leitor_ocr/index.html",
        success=f"CSV atualizado em {path.name} com {count} variavel(is).",
        configuracoes=configuracoes,
    )


@leitor_ocr_bp.post("/api/analisar")
@login_required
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
