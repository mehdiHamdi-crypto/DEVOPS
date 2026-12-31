"""Tests des fonctionnalités avancées : équipes, étiquettes, commentaires,
sous-tâches, notifications, calendrier, rapports, recherche et API v1."""
from datetime import date, timedelta

from app.models import Notification, Tache, Utilisateur, db
from app.services import creer_projet, creer_tache


def _second_utilisateur(app, email="amine@test.local"):
    with app.app_context():
        u = Utilisateur(nom="Amine Kerroumi", email=email)
        u.definir_mot_de_passe("MotDePasse123")
        db.session.add(u)
        db.session.commit()
        return u.id


def _projet_avec_tache(client_connecte):
    client_connecte.post("/projets/nouveau", data={"nom": "Projet équipe"})
    client_connecte.post("/projets/1/taches", data={"titre": "Tâche partagée"})
    return 1


def test_inviter_membre_et_acces(client_connecte, app):
    _second_utilisateur(app)
    _projet_avec_tache(client_connecte)
    reponse = client_connecte.post("/projets/1/membres", data={
        "email": "amine@test.local", "role": "editeur"}, follow_redirects=True)
    assert "ajouté au projet" in reponse.get_data(as_text=True)
    client_connecte.post("/deconnexion")
    client_connecte.post("/connexion", data={"email": "amine@test.local",
                                             "mot_de_passe": "MotDePasse123"})
    assert client_connecte.get("/projets/1").status_code == 200


def test_lecteur_ne_peut_pas_ecrire(client_connecte, app):
    _second_utilisateur(app)
    _projet_avec_tache(client_connecte)
    client_connecte.post("/projets/1/membres", data={
        "email": "amine@test.local", "role": "lecteur"})
    client_connecte.post("/deconnexion")
    client_connecte.post("/connexion", data={"email": "amine@test.local",
                                             "mot_de_passe": "MotDePasse123"})
    assert client_connecte.post("/projets/1/taches",
                                data={"titre": "Interdite"}).status_code == 403
    with app.app_context():
        assert Tache.query.filter_by(titre="Interdite").first() is None
    assert client_connecte.get("/projets/1").status_code == 200


def test_etiquette_et_commentaire(client_connecte):
    _projet_avec_tache(client_connecte)
    client_connecte.post("/projets/1/etiquettes", data={"nom": "DevOps"})
    reponse = client_connecte.post("/taches/1/commentaires",
                                   data={"texte": "Pipeline vert !"},
                                   follow_redirects=True)
    assert "Pipeline vert" in reponse.get_data(as_text=True)
    reponse = client_connecte.get("/projets/1/equipe")
    assert "DevOps" in reponse.get_data(as_text=True)


def test_sous_taches(client_connecte):
    _projet_avec_tache(client_connecte)
    client_connecte.post("/taches/1/sous-taches", data={"titre": "Étape 1"})
    reponse = client_connecte.post("/sous-taches/1/basculer", follow_redirects=True)
    assert "☑" in reponse.get_data(as_text=True)


def test_notifications(client_connecte, app, utilisateur):
    with app.app_context():
        u = db.session.get(Utilisateur, utilisateur)
        db.session.add(Notification(utilisateur=u, titre="Test notification"))
        db.session.commit()
    reponse = client_connecte.get("/notifications")
    assert "Test notification" in reponse.get_data(as_text=True)
    client_connecte.post("/notifications/tout-lire")
    with app.app_context():
        assert Notification.query.filter_by(lue=False).count() == 0


def test_calendrier(client_connecte):
    client_connecte.post("/projets/nouveau", data={"nom": "P"})
    client_connecte.post("/projets/1/taches", data={
        "titre": "Échéance du mois",
        "echeance": date.today().isoformat()})
    reponse = client_connecte.get("/calendrier")
    assert "Échéance du mois" in reponse.get_data(as_text=True)


def test_rapports_et_export_csv(client_connecte):
    _projet_avec_tache(client_connecte)
    reponse = client_connecte.get("/rapports")
    assert "Projet équipe" in reponse.get_data(as_text=True)
    reponse = client_connecte.get("/rapports/export.csv")
    assert reponse.status_code == 200
    assert "Projet équipe" in reponse.get_data(as_text=True)


def test_recherche_globale(client_connecte):
    _projet_avec_tache(client_connecte)
    reponse = client_connecte.get("/recherche?q=partagée")
    assert "Tâche partagée" in reponse.get_data(as_text=True)


def _jeton(client_connecte):
    reponse = client_connecte.post("/api/v1/jetons", data={"nom": "Test"})
    assert reponse.status_code == 201
    return reponse.get_json()["jeton"]


def test_api_v1_sans_jeton(client):
    assert client.get("/api/v1/taches").status_code == 401


def test_api_v1_crud(client_connecte):
    _projet_avec_tache(client_connecte)
    jeton = _jeton(client_connecte)
    entetes = {"Authorization": f"Bearer {jeton}"}
    reponse = client_connecte.get("/api/v1/taches", headers=entetes)
    assert reponse.get_json()["total"] == 1
    reponse = client_connecte.post("/api/v1/taches", headers=entetes, json={
        "projet_id": 1, "titre": "Créée par API", "priorite": "haute"})
    assert reponse.status_code == 201
    tache_id = reponse.get_json()["id"]
    reponse = client_connecte.patch(f"/api/v1/taches/{tache_id}", headers=entetes,
                                    json={"statut": "terminee"})
    assert reponse.get_json()["statut"] == "terminee"
    assert client_connecte.delete(f"/api/v1/taches/{tache_id}",
                                  headers=entetes).status_code == 204


def test_api_v1_jeton_invalide(client_connecte):
    reponse = client_connecte.get("/api/v1/taches",
                                  headers={"Authorization": "Bearer faux"})
    assert reponse.status_code == 401


def test_entetes_securite(client):
    reponse = client.get("/")
    assert reponse.headers["X-Content-Type-Options"] == "nosniff"
    assert reponse.headers["X-Frame-Options"] == "DENY"


def test_worker_rappels(app, utilisateur):
    from app.worker import rappels_echeance
    with app.app_context():
        u = db.session.get(Utilisateur, utilisateur)
        projet = creer_projet(u, "P")
        creer_tache(projet, "À rendre demain",
                    echeance=date.today() + timedelta(days=1), assigne=u)
        assert rappels_echeance() == 1
        assert rappels_echeance() == 0  # pas de doublon le même jour
        assert Notification.query.count() == 1


def test_activite_enregistree(client_connecte, app):
    from app.models import Activite
    _projet_avec_tache(client_connecte)
    with app.app_context():
        assert Activite.query.filter_by(action="tache_creee").count() == 1
