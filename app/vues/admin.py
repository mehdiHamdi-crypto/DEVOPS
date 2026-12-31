"""Administration : comptes et vue d'ensemble de la plateforme."""
from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..models import Projet, Tache, Utilisateur, db

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
@login_required
def _reserve_aux_admins():
    if not current_user.est_admin:
        abort(403)


@bp.route("")
def index():
    return render_template("admin.html",
                           utilisateurs=Utilisateur.query.order_by(Utilisateur.id).all(),
                           totaux={"utilisateurs": Utilisateur.query.count(),
                                   "projets": Projet.query.count(),
                                   "taches": Tache.query.count()})


def _cible(utilisateur_id):
    utilisateur = db.session.get(Utilisateur, utilisateur_id)
    if utilisateur is None:
        abort(404)
    if utilisateur.id == current_user.id:
        flash("Vous ne pouvez pas modifier votre propre compte ici.", "erreur")
        return None
    return utilisateur


@bp.route("/utilisateurs/<int:utilisateur_id>/activer", methods=["POST"])
def basculer_actif(utilisateur_id):
    utilisateur = _cible(utilisateur_id)
    if utilisateur:
        utilisateur.actif = not utilisateur.actif
        if not utilisateur.actif:
            utilisateur.jetons_api.clear()
        db.session.commit()
    return redirect(url_for("admin.index"))


@bp.route("/utilisateurs/<int:utilisateur_id>/role", methods=["POST"])
def basculer_admin(utilisateur_id):
    utilisateur = _cible(utilisateur_id)
    if utilisateur:
        utilisateur.est_admin = not utilisateur.est_admin
        db.session.commit()
    return redirect(url_for("admin.index"))
