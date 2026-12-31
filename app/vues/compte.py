"""Profil, mot de passe et jetons d'API."""
import hashlib
import secrets

from flask import (Blueprint, abort, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_login import current_user, login_required

from ..models import JetonApi, db

bp = Blueprint("compte", __name__)


def _nouveau_jeton(nom):
    brut = "tf_" + secrets.token_urlsafe(32)
    db.session.add(JetonApi(nom=(nom or "Jeton personnel")[:80],
                            empreinte=hashlib.sha256(brut.encode()).hexdigest(),
                            utilisateur=current_user))
    db.session.commit()
    return brut


@bp.route("/compte")
@login_required
def profil():
    return render_template("compte.html", jeton=None)


@bp.route("/compte/profil", methods=["POST"])
@login_required
def modifier():
    nom = request.form.get("nom", "").strip()
    if nom:
        current_user.nom = nom[:80]
        current_user.poste = request.form.get("poste", "").strip()[:80]
        db.session.commit()
        flash("Profil mis à jour.", "succes")
    return redirect(url_for("compte.profil"))


@bp.route("/compte/mot-de-passe", methods=["POST"])
@login_required
def mot_de_passe():
    if not current_user.verifier_mot_de_passe(request.form.get("actuel", "")):
        flash("Mot de passe actuel incorrect.", "erreur")
    elif len(request.form.get("nouveau", "")) < 8:
        flash("Le nouveau mot de passe doit faire 8 caractères minimum.", "erreur")
    else:
        current_user.definir_mot_de_passe(request.form["nouveau"])
        db.session.commit()
        flash("Mot de passe modifié.", "succes")
    return redirect(url_for("compte.profil"))


@bp.route("/compte/jetons", methods=["POST"])
@login_required
def creer_jeton_page():
    # Affiché une seule fois, sans passer par la session.
    return render_template("compte.html", jeton=_nouveau_jeton(request.form.get("nom")))


@bp.route("/compte/jetons/<int:jeton_id>/revoquer", methods=["POST"])
@login_required
def revoquer(jeton_id):
    jeton = db.session.get(JetonApi, jeton_id)
    if jeton is None or jeton.utilisateur_id != current_user.id:
        abort(404)
    db.session.delete(jeton)
    db.session.commit()
    flash("Jeton révoqué.", "succes")
    return redirect(url_for("compte.profil"))


@bp.route("/api/v1/jetons", methods=["POST"])
@login_required
def creer_jeton():
    brut = _nouveau_jeton(request.form.get("nom"))
    return jsonify(jeton=brut, message="Conservez ce jeton : il ne sera plus affiché."), 201
