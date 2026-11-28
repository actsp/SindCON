from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from purchase_module import create_purchase_blueprint


db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.secret_key = "dev-compras-secret"
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///compras.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["PURCHASE_SCRAPER_TIMEOUT"] = 8

    db.init_app(app)
    app.register_blueprint(create_purchase_blueprint(db=db), url_prefix="/compras")

    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
