from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from documents_module import create_documents_blueprint

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.secret_key = "troque-esta-chave"
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///documentos.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["DOCUMENTS_STORAGE_FOLDER"] = "instance/documentos"
    app.config["DOCUMENTS_THUMBNAIL_FOLDER"] = "instance/documentos_thumbs"

    db.init_app(app)
    app.register_blueprint(create_documents_blueprint(db=db), url_prefix="/documentos")

    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
