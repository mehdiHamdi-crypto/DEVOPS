def test_accueil(client):
    reponse = client.get("/")
    assert reponse.status_code == 200
    assert "TaskFlow" in reponse.get_data(as_text=True)


def test_health(client):
    reponse = client.get("/health")
    assert reponse.status_code == 200
    assert reponse.get_json()["statut"] == "ok"


def test_metrics(client):
    client.get("/")
    reponse = client.get("/metrics")
    assert reponse.status_code == 200
    assert "taskflow_http_requetes_total" in reponse.get_data(as_text=True)


def test_tableau_de_bord_protege(client):
    reponse = client.get("/tableau-de-bord")
    assert reponse.status_code == 302
    assert "/connexion" in reponse.headers["Location"]


def test_inscription_et_connexion(client):
    reponse = client.post("/inscription", data={
        "nom": "Amine Kerroumi", "email": "amine@test.local",
        "mot_de_passe": "MotDePasse123"}, follow_redirects=True)
    assert reponse.status_code == 200
    assert "Amine Kerroumi" in reponse.get_data(as_text=True)


def test_connexion_refusee(client, utilisateur):
    reponse = client.post("/connexion", data={
        "email": "mehdi@test.local", "mot_de_passe": "mauvais"})
    assert "incorrect" in reponse.get_data(as_text=True)


def test_creer_projet_et_tache(client_connecte):
    reponse = client_connecte.post("/projets/nouveau", data={"nom": "Projet test"},
                                   follow_redirects=True)
    assert "Projet test" in reponse.get_data(as_text=True)
    reponse = client_connecte.post("/projets/1/taches", data={
        "titre": "Première tâche", "priorite": "haute"}, follow_redirects=True)
    assert "Première tâche" in reponse.get_data(as_text=True)


def test_api_taches(client_connecte):
    client_connecte.post("/projets/nouveau", data={"nom": "P"})
    client_connecte.post("/projets/1/taches", data={"titre": "T1"})
    reponse = client_connecte.get("/api/taches")
    assert reponse.status_code == 200
    assert reponse.get_json()["taches"][0]["titre"] == "T1"


def test_api_statistiques(client_connecte):
    reponse = client_connecte.get("/api/statistiques")
    assert reponse.get_json()["projets"] == 0


def test_projet_autrui_interdit(client, utilisateur, app):
    from app.models import Projet, Utilisateur, db
    with app.app_context():
        autre = Utilisateur(nom="Autre", email="autre@test.local")
        autre.definir_mot_de_passe("MotDePasse123")
        db.session.add(autre)
        db.session.flush()
        projet = Projet(nom="Secret", proprietaire=autre)
        db.session.add(projet)
        db.session.commit()
        projet_id = projet.id
    client.post("/connexion", data={"email": "mehdi@test.local",
                                    "mot_de_passe": "MotDePasse123"})
    assert client.get(f"/projets/{projet_id}").status_code == 403
