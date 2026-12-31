"""Tests de la version 2 : fiche tâche, Kanban, sprints, fichiers, comptes et migrations."""
import io
from datetime import date, datetime, timedelta

from flask_migrate import upgrade
from sqlalchemy import inspect, text

from app import create_app, limiteur, migrer_base
from app.config import TestConfig
from app.models import PieceJointe, Projet, SaisieTemps, Sprint, Tache, Utilisateur, db
from app.services import burndown, changer_statut, creer_projet, creer_sprint, creer_tache


def _preparer(client):
    client.post("/projets/nouveau", data={"nom": "P"})
    client.post("/projets/1/taches", data={"titre": "A"})
    client.post("/projets/1/taches", data={"titre": "B"})


def _autre(email="autre@test.local"):
    u = Utilisateur(nom="Autre Personne", email=email)
    u.definir_mot_de_passe("MotDePasse123")
    db.session.add(u)
    db.session.commit()
    return u


def test_pages_principales(client_connecte):
    _preparer(client_connecte)
    for url in ("/tableau-de-bord", "/projets", "/projets?archives=1", "/projets/1",
                "/projets/1/liste", "/projets/1/sprints", "/projets/1/equipe",
                "/projets/1/reglages", "/taches/1", "/calendrier", "/rapports",
                "/recherche?q=A", "/notifications", "/compte"):
        assert client_connecte.get(url).status_code == 200, url


def test_modifier_tache(client_connecte, app):
    _preparer(client_connecte)
    client_connecte.post("/taches/1/modifier", data={
        "titre": "Nouveau titre", "priorite": "haute", "estimation_h": "2,5"})
    tache = db.session.get(Tache, 1)
    assert (tache.titre, tache.priorite, tache.estimation_h) == ("Nouveau titre", "haute", 2.5)


def test_assignation_limitee_aux_membres(client_connecte):
    _preparer(client_connecte)
    autre = _autre()
    client_connecte.post("/taches/1/modifier", data={
        "titre": "A", "priorite": "basse", "assigne_id": autre.id})
    assert db.session.get(Tache, 1).assigne is None


def test_deplacer_dans_le_kanban(client_connecte):
    _preparer(client_connecte)
    reponse = client_connecte.post("/taches/2/deplacer",
                                   json={"statut": "terminee", "ordre": [2]})
    assert reponse.get_json()["avancement"] == 50
    assert db.session.get(Tache, 2).statut == "terminee"
    assert client_connecte.post("/taches/2/deplacer",
                                json={"statut": "autre"}).status_code == 400


def test_dependance_circulaire_refusee(client_connecte):
    _preparer(client_connecte)
    client_connecte.post("/taches/1/dependances", data={"bloquante_id": 2})
    client_connecte.post("/taches/2/dependances", data={"bloquante_id": 1})
    assert db.session.get(Tache, 1).bloquee
    assert db.session.get(Tache, 2).bloquantes == []
    client_connecte.post("/taches/2/supprimer")
    assert db.session.get(Tache, 1).bloquantes == []


def test_saisie_du_temps(client_connecte):
    _preparer(client_connecte)
    client_connecte.post("/taches/1/temps", data={"minutes": "90"})
    client_connecte.post("/taches/1/temps", data={"minutes": "-5"})
    assert SaisieTemps.query.count() == 1
    assert db.session.get(Tache, 1).temps_passe_h == 1.5


def test_piece_jointe(client_connecte, client):
    _preparer(client_connecte)
    client_connecte.post("/taches/1/fichiers", data={
        "fichier": (io.BytesIO(b"bonjour"), "note.txt")})
    client_connecte.post("/taches/1/fichiers", data={
        "fichier": (io.BytesIO(b"<script>"), "page.html")})
    assert PieceJointe.query.count() == 1
    reponse = client_connecte.get("/fichiers/1")
    assert reponse.data == b"bonjour"
    assert "attachment" in reponse.headers["Content-Disposition"]
    client_connecte.post("/deconnexion")
    _autre()
    client.post("/connexion", data={"email": "autre@test.local", "mot_de_passe": "MotDePasse123"})
    assert client.get("/fichiers/1").status_code == 403


def test_sprint_et_burndown(app, utilisateur):
    u = db.session.get(Utilisateur, utilisateur)
    projet = creer_projet(u, "P")
    sprint = creer_sprint(projet, "S1", date.today() - timedelta(days=2),
                          date.today() + timedelta(days=2))
    taches = [creer_tache(projet, nom) for nom in ("A", "B")]
    for tache in taches:
        tache.sprint = sprint
    changer_statut(taches[0], "terminee")
    taches[0].terminee_le = datetime.now() - timedelta(days=1)
    db.session.commit()
    courbe = burndown(sprint)
    assert courbe["ideal"][0] == 2 and courbe["ideal"][-1] == 0
    assert courbe["reel"] == [2, 1, 1]


def test_un_seul_sprint_actif(client_connecte):
    _preparer(client_connecte)
    donnees = {"debut": "2027-01-04", "fin": "2027-01-15"}
    for nom in ("S1", "S2"):
        client_connecte.post("/projets/1/sprints", data={"nom": nom, **donnees})
    client_connecte.post("/sprints/1/statut", data={"statut": "actif"})
    client_connecte.post("/sprints/2/statut", data={"statut": "actif"})
    assert Sprint.query.filter_by(statut="actif").count() == 1


def test_archiver_et_supprimer_projet(client_connecte):
    _preparer(client_connecte)
    client_connecte.post("/projets/1/archiver")
    assert db.session.get(Projet, 1).archive
    client_connecte.post("/projets/1/supprimer", data={"confirmation": "mauvais"})
    assert db.session.get(Projet, 1)
    client_connecte.post("/projets/1/supprimer", data={"confirmation": "P"})
    assert Projet.query.count() == 0 and Tache.query.count() == 0


def test_admin_reserve_et_desactivation(client_connecte, utilisateur):
    assert client_connecte.get("/admin").status_code == 403
    moi = db.session.get(Utilisateur, utilisateur)
    moi.est_admin = True
    autre = _autre()
    assert client_connecte.get("/admin").status_code == 200
    client_connecte.post(f"/admin/utilisateurs/{autre.id}/activer")
    assert not db.session.get(Utilisateur, autre.id).actif


def test_force_brute_bloquee(client, utilisateur):
    limiteur.reinitialiser()
    for _ in range(limiteur.MAX_ECHECS):
        client.post("/connexion", data={"email": "mehdi@test.local", "mot_de_passe": "x"})
    reponse = client.post("/connexion", data={
        "email": "mehdi@test.local", "mot_de_passe": "MotDePasse123"})
    assert reponse.status_code == 429
    limiteur.reinitialiser()


def test_pas_de_redirection_externe(client, utilisateur):
    reponse = client.post("/connexion?next=//pirate.example", data={
        "email": "mehdi@test.local", "mot_de_passe": "MotDePasse123"})
    assert "pirate" not in reponse.headers["Location"]


def test_reinitialisation_usage_unique(client, utilisateur):
    from app.vues.auth import jeton_reinitialisation
    jeton = jeton_reinitialisation(db.session.get(Utilisateur, utilisateur))
    client.post(f"/reinitialiser/{jeton}", data={"mot_de_passe": "NouveauPasse1"})
    assert db.session.get(Utilisateur, utilisateur).verifier_mot_de_passe("NouveauPasse1")
    assert client.get(f"/reinitialiser/{jeton}").status_code == 302


def test_export_csv_neutralise_les_formules(client_connecte):
    client_connecte.post("/projets/nouveau", data={"nom": "=1+1"})
    assert "'=1+1" in client_connecte.get("/rapports/export.csv").get_data(as_text=True)


def test_api_avec_csrf_actif(tmp_path):
    """L'API par jeton doit fonctionner même avec la protection CSRF activée."""
    class Avec(TestConfig):
        WTF_CSRF_ENABLED = True

    app = create_app(Avec)
    with app.app_context():
        db.create_all()
        reponse = app.test_client().post("/api/v1/taches", json={})
        assert reponse.status_code == 401
        db.drop_all()


def test_migration_depuis_la_version_1(tmp_path):
    class Fichier(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'v1.db'}"

    app = create_app(Fichier)
    with app.app_context():
        upgrade(revision="0001_initial")
        db.session.execute(text(
            "INSERT INTO utilisateurs (nom, email, mot_de_passe_hash) "
            "VALUES ('Ancien', 'a@b.c', 'x')"))
        db.session.execute(text("DROP TABLE alembic_version"))  # comme la v1.0
        db.session.commit()
        migrer_base()
        assert "sprints" in inspect(db.engine).get_table_names()
        ancien = Utilisateur.query.one()
        assert ancien.actif and not ancien.est_admin
        db.session.remove()
        db.engine.dispose()
