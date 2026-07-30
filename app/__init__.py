from pathlib import Path
from flask import Flask, jsonify
from config import BaseConfig
from .extensions import db, migrate, login_manager, csrf, openapi
from .version import get_version

def create_app(config_object=BaseConfig):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_object)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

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

    from .auth.routes import auth_bp
    from .main.routes import main_bp
    from .maintenance.routes import maintenance_bp
    from .reports.routes import reports_bp
    from .operations.routes import operations_bp
    from .ai.routes import ai_bp
    from .leitor_ocr.routes import leitor_ocr_bp
    from .admin.routes import admin_bp
    from .api.routes import blp as api_blp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(maintenance_bp, url_prefix="/manutencao")
    app.register_blueprint(reports_bp, url_prefix="/relatorios")
    app.register_blueprint(operations_bp, url_prefix="/operacoes")
    app.register_blueprint(ai_bp, url_prefix="/ia")
    app.register_blueprint(leitor_ocr_bp, url_prefix="/leitor-ocr")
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

    from .cli import register_commands
    register_commands(app)

    return app
