from datetime import date, timedelta

import pytest

from app.models import Utilisateur
from app.services import ErreurTache, changer_statut, creer_projet, creer_tache, statistiques


def _utilisateur():
    return Utilisateur.query.first()


def test_creer_projet(app, utilisateur):
    with app.app_context():
        projet = creer_projet(_utilisateur(), "Site vitrine")
        assert projet.id is not None
        assert projet.avancement == 0


def test_projet_sans_nom_refuse(app, utilisateur):
    with app.app_context():
        with pytest.raises(ErreurTache):
            creer_projet(_utilisateur(), "   ")


def test_creer_tache(app, utilisateur):
    with app.app_context():
        projet = creer_projet(_utilisateur(), "P")
        tache = creer_tache(projet, "Écrire les tests", priorite="haute")
        assert tache.statut == "a_faire"
        assert tache.libelle_priorite == "Haute"


def test_tache_sans_titre_refusee(app, utilisateur):
    with app.app_context():
        projet = creer_projet(_utilisateur(), "P")
        with pytest.raises(ErreurTache):
            creer_tache(projet, "")


def test_priorite_invalide_refusee(app, utilisateur):
    with app.app_context():
        projet = creer_projet(_utilisateur(), "P")
        with pytest.raises(ErreurTache):
            creer_tache(projet, "T", priorite="urgentissime")


def test_changer_statut(app, utilisateur):
    with app.app_context():
        projet = creer_projet(_utilisateur(), "P")
        tache = creer_tache(projet, "T")
        changer_statut(tache, "terminee")
        assert tache.terminee_le is not None
        assert projet.avancement == 100


def test_statut_invalide_refuse(app, utilisateur):
    with app.app_context():
        projet = creer_projet(_utilisateur(), "P")
        tache = creer_tache(projet, "T")
        with pytest.raises(ErreurTache):
            changer_statut(tache, "presque")


def test_tache_en_retard(app, utilisateur):
    with app.app_context():
        projet = creer_projet(_utilisateur(), "P")
        tache = creer_tache(projet, "T", echeance=date.today() - timedelta(days=1))
        assert tache.en_retard is True
        changer_statut(tache, "terminee")
        assert tache.en_retard is False


def test_statistiques(app, utilisateur):
    with app.app_context():
        u = _utilisateur()
        projet = creer_projet(u, "P")
        creer_tache(projet, "A")
        t2 = creer_tache(projet, "B")
        changer_statut(t2, "terminee")
        stats = statistiques(u)
        assert stats["taches"] == 2
        assert stats["avancement"] == 50


def test_mot_de_passe_hache(app, utilisateur):
    with app.app_context():
        u = _utilisateur()
        assert u.mot_de_passe_hash != "MotDePasse123"
        assert u.verifier_mot_de_passe("MotDePasse123")
        assert not u.verifier_mot_de_passe("mauvais")
