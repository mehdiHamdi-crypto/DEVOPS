"""API JSON de session et API REST v1 (jeton personnel)."""
import hashlib
from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from .. import csrf
from ..models import LIBELLES_STATUT, PRIORITES, STATUTS, JetonApi, Projet, Tache, db
from ..services import (ErreurTache, changer_statut, creer_tache, enregistrer_activite,
                        projets_accessibles, role_dans_projet, statistiques,
                        supprimer_tache)

bp = Blueprint("api", __name__)
# Les routes v1 s'authentifient par en-tête Authorization, pas par cookie :
# elles ne sont pas exposées au CSRF.
csrf.exempt(bp)


def _utilisateur_api():
    entete = request.headers.get("Authorization", "")
    if not entete.startswith("Bearer "):
        return None
    empreinte = hashlib.sha256(entete[7:].strip().encode()).hexdigest()
    jeton = JetonApi.query.filter_by(empreinte=empreinte).first()
    if jeton is None or not jeton.utilisateur.actif:
        return None
    jeton.dernier_usage = datetime.now()
    db.session.commit()
    return jeton.utilisateur


def _non_authentifie():
    return jsonify(erreur="Jeton manquant ou invalide"), 401


def _ids(utilisateur):
    return [p.id for p in projets_accessibles(utilisateur)] or [0]


@bp.route("/api/taches")
@login_required
def taches_session():
    taches = (Tache.query.filter(Tache.projet_id.in_(_ids(current_user)))
              .order_by(Tache.echeance.is_(None), Tache.echeance).all())
    return jsonify(taches=[t.vers_dict() for t in taches])


@bp.route("/api/statistiques")
@login_required
def statistiques_session():
    return jsonify(statistiques(current_user))


@bp.route("/api/v1/projets")
def projets():
    utilisateur = _utilisateur_api()
    if utilisateur is None:
        return _non_authentifie()
    return jsonify(projets=[
        {"id": p.id, "nom": p.nom, "avancement": p.avancement,
         "role": role_dans_projet(utilisateur, p)}
        for p in projets_accessibles(utilisateur)])


@bp.route("/api/v1/taches", methods=["GET", "POST"])
def taches():
    utilisateur = _utilisateur_api()
    if utilisateur is None:
        return _non_authentifie()
    if request.method == "GET":
        requete = Tache.query.filter(Tache.projet_id.in_(_ids(utilisateur)))
        if request.args.get("statut") in LIBELLES_STATUT:
            requete = requete.filter_by(statut=request.args["statut"])
        page = requete.order_by(Tache.id).paginate(
            page=max(request.args.get("page", 1, type=int), 1),
            per_page=min(max(request.args.get("per_page", 20, type=int), 1), 100),
            error_out=False)
        return jsonify(taches=[t.vers_dict() for t in page.items],
                       page=page.page, pages=page.pages, total=page.total)
    donnees = request.get_json(silent=True)
    if not isinstance(donnees, dict) or not isinstance(donnees.get("projet_id"), int):
        return jsonify(erreur="Corps JSON avec projet_id et titre attendu"), 400
    projet = db.session.get(Projet, donnees["projet_id"])
    if projet is None or role_dans_projet(utilisateur, projet) in (None, "lecteur"):
        return jsonify(erreur="Projet introuvable ou accès refusé"), 403
    if not all(isinstance(donnees.get(c, ""), str) for c in ("titre", "description")):
        return jsonify(erreur="titre et description doivent être des textes"), 400
    try:
        tache = creer_tache(projet, donnees.get("titre"), donnees.get("description", ""),
                            donnees.get("priorite", "moyenne"))
    except ErreurTache as erreur:
        return jsonify(erreur=str(erreur)), 400
    enregistrer_activite("tache_creee_api", tache.titre, projet, utilisateur)
    return jsonify(tache.vers_dict()), 201


@bp.route("/api/v1/taches/<int:tache_id>", methods=["GET", "PATCH", "DELETE"])
def tache(tache_id):
    utilisateur = _utilisateur_api()
    if utilisateur is None:
        return _non_authentifie()
    cible = db.session.get(Tache, tache_id)
    if cible is None or role_dans_projet(utilisateur, cible.projet) is None:
        return jsonify(erreur="Tâche introuvable"), 404
    if request.method == "GET":
        return jsonify(cible.vers_dict())
    if role_dans_projet(utilisateur, cible.projet) == "lecteur":
        return jsonify(erreur="Accès en lecture seule"), 403
    if request.method == "DELETE":
        supprimer_tache(cible, utilisateur)
        return "", 204
    donnees = request.get_json(silent=True)
    if not isinstance(donnees, dict):
        return jsonify(erreur="Corps JSON attendu"), 400
    titre = donnees.get("titre", cible.titre)
    priorite = donnees.get("priorite", cible.priorite)
    statut = donnees.get("statut", cible.statut)
    if (not isinstance(titre, str) or not titre.strip()
            or priorite not in PRIORITES or statut not in STATUTS):
        return jsonify(erreur="titre, priorite ou statut invalide"), 400
    cible.titre = titre.strip()[:160]
    cible.priorite = priorite
    db.session.commit()
    changer_statut(cible, statut)
    return jsonify(cible.vers_dict())
