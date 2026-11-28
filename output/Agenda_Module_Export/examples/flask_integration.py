from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from agenda_module import create_agenda_blueprint


db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "dev-agenda-secret"
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///agenda.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
    app.register_blueprint(create_agenda_blueprint(db=db), url_prefix="/agenda")

    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
