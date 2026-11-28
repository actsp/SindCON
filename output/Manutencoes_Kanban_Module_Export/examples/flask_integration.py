from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from maintenance_kanban_module import create_maintenance_blueprint

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.secret_key = "troque-esta-chave"
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///manutencoes.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
    app.register_blueprint(
        create_maintenance_blueprint(db=db),
        url_prefix="/manutencoes",
    )

    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
