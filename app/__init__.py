from pathlib import Path
from flask import Flask, jsonify, redirect, request, url_for
from werkzeug.middleware.proxy_fix import ProxyFix
from config import BaseConfig
from .extensions import db, migrate, login_manager, csrf, openapi
from .version import get_version
from .branding import PRODUCT_CREDIT

def create_app(config_object=BaseConfig):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_object)
    app.context_processor(lambda: {"product_credit": PRODUCT_CREDIT, "app_version": get_version()})
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["DOCUMENTS_STORAGE_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["DOCUMENTS_THUMBNAIL_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    openapi.init_app(app)
    from .audit import register_audit_listeners
    register_audit_listeners()

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Faça login para continuar."

    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.before_request
    def enforce_https():
        if app.config.get("FORCE_HTTPS") and request.headers.get("X-Forwarded-Proto", request.scheme) != "https":
            return redirect(request.url.replace("http://", "https://", 1), code=301)

    from .auth.routes import auth_bp
    from .main.routes import main_bp
    from .maintenance.routes import maintenance_bp
    from .reports.routes import reports_bp
    from .operations.routes import operations_bp
    from .ai.routes import ai_bp
    from .leitor_ocr.routes import leitor_ocr_bp
    from .documents.routes import documents_bp
    from .third_parties.routes import third_parties_bp
    from .waste_management.routes import waste_management_bp
    from .admin.routes import admin_bp
    from .api.routes import blp as api_blp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(maintenance_bp, url_prefix="/manutencao")
    app.register_blueprint(reports_bp, url_prefix="/relatorios")
    app.register_blueprint(operations_bp, url_prefix="/operacoes")
    app.register_blueprint(ai_bp, url_prefix="/ia")
    app.register_blueprint(leitor_ocr_bp, url_prefix="/leitor-ocr")
    app.register_blueprint(documents_bp, url_prefix="/documentos")
    app.register_blueprint(third_parties_bp, url_prefix="/terceiros")
    app.register_blueprint(waste_management_bp, url_prefix="/gestao-residuos")
    app.register_blueprint(admin_bp)
    openapi.register_blueprint(api_blp)
    csrf.exempt(api_blp)

    from flask import send_from_directory

    @app.route("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    @app.get("/manifest.json")
    def manifest():
        return send_from_directory(app.static_folder, "manifest.json")

    @app.get("/service-worker.js")
    def service_worker():
        return send_from_directory(app.static_folder, "service-worker.js", mimetype="application/javascript")

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", application="SindCON", version=get_version(), feature="Animated Bottom Tab Bar")

    @app.get("/privacidade")
    def privacy_policy():
        from flask import render_template

        return render_template("privacy.html")

    @app.get("/documentos")
    def documents_shortcut():
        return redirect(url_for("documents.index"), code=302)

    @app.get("/documentacao")
    def documents_alias():
        return redirect(url_for("documents.index"), code=302)

    @app.get("/leitor_ocr")
    @app.get("/Leitor_OCR")
    @app.get("/leitor-ocr")
    def leitor_ocr_alias():
        return redirect(url_for("leitor_ocr.index"), code=302)

    from .cli import register_commands
    register_commands(app)

    return app
