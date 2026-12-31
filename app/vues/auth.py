"""Inscription, connexion et réinitialisation du mot de passe."""
import logging

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from itsdangerous import BadData, URLSafeTimedSerializer

from .. import limiteur, metrics
from ..courriel import envoyer_email
from ..models import Utilisateur, db
from .commun import chemin_local

bp = Blueprint("auth", __name__)


def _signataire():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="mot-de-passe")


def jeton_reinitialisation(utilisateur):
    # La fin de l'ancienne empreinte rend le lien inutilisable après le changement.
    return _signataire().dumps([utilisateur.id, utilisateur.mot_de_passe_hash[-12:]])


def _utilisateur_du_jeton(jeton):
    try:
        identifiant, empreinte = _signataire().loads(jeton, max_age=3600)
    except (BadData, ValueError):
        return None
    utilisateur = db.session.get(Utilisateur, identifiant)
    if utilisateur and utilisateur.mot_de_passe_hash[-12:] == empreinte:
        return utilisateur
    return None


@bp.route("/")
def accueil():
    if current_user.is_authenticated:
        return redirect(url_for("tableau.tableau_de_bord"))
    return render_template("accueil.html")


@bp.route("/inscription", methods=["GET", "POST"])
def inscription():
    if request.method == "POST":
        nom = request.form.get("nom", "").strip()[:80]
        email = request.form.get("email", "").strip().lower()[:120]
        mot_de_passe = request.form.get("mot_de_passe", "")
        if not nom or "@" not in email or len(mot_de_passe) < 8:
            flash("Nom, e-mail et mot de passe de 8 caractères minimum requis.", "erreur")
        elif Utilisateur.query.filter_by(email=email).first():
            flash("Un compte existe déjà avec cet e-mail.", "erreur")
        else:
            utilisateur = Utilisateur(nom=nom, email=email)
            utilisateur.definir_mot_de_passe(mot_de_passe)
            db.session.add(utilisateur)
            db.session.commit()
            login_user(utilisateur)
            return redirect(url_for("tableau.tableau_de_bord"))
    return render_template("inscription.html")


@bp.route("/connexion", methods=["GET", "POST"])
def connexion():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        cle = f"{request.remote_addr}:{email}"
        if limiteur.est_bloque(cle):
            flash("Trop de tentatives. Réessayez dans quelques minutes.", "erreur")
            return render_template("connexion.html"), 429
        utilisateur = Utilisateur.query.filter_by(email=email).first()
        if (utilisateur and utilisateur.verifier_mot_de_passe(
                request.form.get("mot_de_passe", "")) and login_user(utilisateur)):
            limiteur.reinitialiser(cle)
            metrics.CONNEXIONS.labels(resultat="reussie").inc()
            suite = chemin_local(request.args.get("next"))
            return redirect(suite or url_for("tableau.tableau_de_bord"))
        limiteur.noter_echec(cle)
        metrics.CONNEXIONS.labels(resultat="echouee").inc()
        flash("E-mail ou mot de passe incorrect.", "erreur")
    return render_template("connexion.html")


@bp.route("/deconnexion", methods=["POST"])
@login_required
def deconnexion():
    logout_user()
    return redirect(url_for("auth.accueil"))


@bp.route("/mot-de-passe-oublie", methods=["GET", "POST"])
def mot_de_passe_oublie():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        utilisateur = Utilisateur.query.filter_by(email=email, actif=True).first()
        if utilisateur:
            # L'adresse vient de la configuration, jamais de l'en-tête Host.
            lien = current_app.config["URL_APPLICATION"].rstrip("/") + url_for(
                "auth.reinitialiser", jeton=jeton_reinitialisation(utilisateur))
            try:
                envoyer_email(utilisateur.email, "Réinitialisation de votre mot de passe",
                              f"Bonjour {utilisateur.nom},\n\nLien valable 1 heure :\n{lien}\n")
            except Exception:
                logging.getLogger("taskflow").exception("E-mail non envoyé")
        # Même message dans tous les cas : ne pas révéler les comptes existants.
        flash("Si ce compte existe, un lien vient d'être envoyé.", "succes")
        return redirect(url_for("auth.connexion"))
    return render_template("mot_de_passe_oublie.html")


@bp.route("/reinitialiser/<jeton>", methods=["GET", "POST"])
def reinitialiser(jeton):
    utilisateur = _utilisateur_du_jeton(jeton)
    if utilisateur is None:
        flash("Lien invalide ou expiré.", "erreur")
        return redirect(url_for("auth.mot_de_passe_oublie"))
    if request.method == "POST":
        nouveau = request.form.get("mot_de_passe", "")
        if len(nouveau) < 8:
            flash("8 caractères minimum.", "erreur")
        else:
            utilisateur.definir_mot_de_passe(nouveau)
            db.session.commit()
            flash("Mot de passe modifié. Connectez-vous.", "succes")
            return redirect(url_for("auth.connexion"))
    return render_template("reinitialiser.html")
