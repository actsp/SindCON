import pytest
from app import create_app
from config import TestConfig
from app.extensions import db
from app.models import Condominium, User, Location

@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        c = Condominium(name="Teste")
        db.session.add(c); db.session.flush()
        u = User(condominium_id=c.id,name="Admin",email="admin@test.com",role="sindico")
        u.set_password("123456")
        l = Location(condominium_id=c.id,name="Portaria")
        db.session.add_all([u,l]); db.session.commit()
    yield app

@pytest.fixture()
def client(app):
    return app.test_client()

@pytest.fixture()
def auth(client):
    client.post("/login", data={"email":"admin@test.com","password":"123456"}, follow_redirects=True)
    return client
