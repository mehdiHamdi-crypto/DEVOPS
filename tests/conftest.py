import pytest

from app import create_app
from app.config import TestConfig
from app.models import Utilisateur, db


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def utilisateur(app):
    with app.app_context():
        u = Utilisateur(nom="Mehdi Hamdi", email="mehdi@test.local")
        u.definir_mot_de_passe("MotDePasse123")
        db.session.add(u)
        db.session.commit()
        return u.id


@pytest.fixture()
def client_connecte(client, utilisateur):
    client.post("/connexion", data={"email": "mehdi@test.local",
                                    "mot_de_passe": "MotDePasse123"})
    return client
