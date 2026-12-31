"""Projets : Kanban, liste, équipe, étiquettes et réglages."""
import re

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import (LIBELLES_PRIORITE, LIBELLES_STATUT, Etiquette, MembreProjet,
                      Tache, Utilisateur, db)
from ..services import (ErreurTache, creer_projet, creer_tache, enregistrer_activite,
                        lire_date, lire_heures, membres_du_projet, notifier,
                        projets_accessibles, role_dans_projet)
from .commun import projet_ou_404

bp = Blueprint("projets", __name__)
MODELE_COULEUR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _couleur(valeur, defaut="#4F46E5"):
    return valeur if MODELE_COULEUR.match(valeur or "") else defaut


def _contexte(projet, onglet):
    return {"projet": projet, "onglet": onglet,
            "role": role_dans_projet(current_user, projet),
            "membres": membres_du_projet(projet),
            "libelles_statut": LIBELLES_STATUT, "libelles_priorite": LIBELLES_PRIORITE}


def _taches_filtrees(projet):
    filtres = {cle: request.args.get(cle, "").strip()
               for cle in ("q", "statut", "priorite", "assigne", "sprint")}
    requete = Tache.query.filter_by(projet_id=projet.id)
    if filtres["q"]:
        requete = requete.filter(Tache.titre.icontains(filtres["q"], autoescape=True))
    if filtres["statut"] in LIBELLES_STATUT:
        requete = requete.filter_by(statut=filtres["statut"])
    if filtres["priorite"] in LIBELLES_PRIORITE:
        requete = requete.filter_by(priorite=filtres["priorite"])
    if filtres["assigne"].isdigit():
        requete = requete.filter_by(assigne_id=int(filtres["assigne"]))
    if filtres["sprint"].isdigit():
        requete = requete.filter_by(sprint_id=int(filtres["sprint"]))
    taches = requete.order_by(Tache.position, Tache.echeance.is_(None),
                              Tache.echeance, Tache.id).all()
    return taches, filtres


@bp.route("/projets")
@login_required
def liste():
    archives = request.args.get("archives") == "1"
    return render_template("projets.html", archives=archives,
                           projets=projets_accessibles(current_user, archives=archives))


@bp.route("/projets/nouveau", methods=["GET", "POST"])
@login_required
def nouveau():
    if request.method == "POST":
        try:
            projet = creer_projet(current_user, request.form.get("nom"),
                                  request.form.get("description"),
                                  _couleur(request.form.get("couleur")))
        except ErreurTache as erreur:
            flash(str(erreur), "erreur")
        else:
            enregistrer_activite("projet_cree", projet.nom, projet, current_user)
            flash("Projet créé.", "succes")
            return redirect(url_for("projets.kanban", projet_id=projet.id))
    return render_template("projet_form.html")


@bp.route("/projets/<int:projet_id>")
@login_required
def kanban(projet_id):
    projet = projet_ou_404(projet_id)
    taches, filtres = _taches_filtrees(projet)
    return render_template("kanban.html", taches=taches, filtres=filtres,
                           **_contexte(projet, "kanban"))


@bp.route("/projets/<int:projet_id>/liste")
@login_required
def vue_liste(projet_id):
    projet = projet_ou_404(projet_id)
    taches, filtres = _taches_filtrees(projet)
    return render_template("liste.html", taches=taches, filtres=filtres,
                           **_contexte(projet, "liste"))


@bp.route("/projets/<int:projet_id>/taches", methods=["POST"])
@login_required
def nouvelle_tache(projet_id):
    projet = projet_ou_404(projet_id, ecriture=True)
    assigne_id = request.form.get("assigne_id", type=int)
    assigne = next((u for u in membres_du_projet(projet) if u.id == assigne_id), None)
    sprint_id = request.form.get("sprint_id", type=int)
    try:
        echeance = lire_date(request.form.get("echeance"))
        estimation = lire_heures(request.form.get("estimation_h"))
        tache = creer_tache(projet, request.form.get("titre"),
                            request.form.get("description"),
                            request.form.get("priorite", "moyenne"), echeance, assigne)
    except ErreurTache as erreur:
        flash(str(erreur), "erreur")
    else:
        tache.estimation_h = estimation
        tache.sprint_id = next((s.id for s in projet.sprints if s.id == sprint_id), None)
        db.session.commit()
        enregistrer_activite("tache_creee", tache.titre, projet, current_user)
        if assigne and assigne.id != current_user.id:
            notifier(assigne, "Nouvelle tâche assignée",
                     f"{current_user.nom} vous a assigné « {tache.titre} ».")
        flash("Tâche créée.", "succes")
    return redirect(url_for("projets.kanban", projet_id=projet.id))


@bp.route("/projets/<int:projet_id>/equipe")
@login_required
def equipe(projet_id):
    projet = projet_ou_404(projet_id)
    return render_template("equipe.html", **_contexte(projet, "equipe"))


@bp.route("/projets/<int:projet_id>/membres", methods=["POST"])
@login_required
def ajouter_membre(projet_id):
    projet = projet_ou_404(projet_id, proprietaire=True)
    email = request.form.get("email", "").strip().lower()
    role = request.form.get("role", "editeur")
    invite = Utilisateur.query.filter_by(email=email, actif=True).first()
    if invite is None:
        flash("Aucun compte actif avec cet e-mail.", "erreur")
    elif role not in ("editeur", "lecteur"):
        flash("Rôle invalide.", "erreur")
    elif role_dans_projet(invite, projet):
        flash("Cette personne est déjà membre du projet.", "erreur")
    else:
        db.session.add(MembreProjet(projet=projet, utilisateur=invite, role=role))
        db.session.commit()
        enregistrer_activite("membre_ajoute", invite.email, projet, current_user)
        notifier(invite, "Invitation à un projet",
                 f"{current_user.nom} vous a ajouté au projet « {projet.nom} » ({role}).")
        flash(f"{invite.nom} ajouté au projet comme {role}.", "succes")
    return redirect(url_for("projets.equipe", projet_id=projet.id))


@bp.route("/projets/<int:projet_id>/membres/<int:membre_id>/retirer", methods=["POST"])
@login_required
def retirer_membre(projet_id, membre_id):
    projet = projet_ou_404(projet_id, proprietaire=True)
    membre = db.session.get(MembreProjet, membre_id)
    if membre is None or membre.projet_id != projet.id:
        abort(404)
    for tache in projet.taches:
        if tache.assigne_id == membre.utilisateur_id:
            tache.assigne = None
    enregistrer_activite("membre_retire", membre.utilisateur.email, projet, current_user)
    db.session.delete(membre)
    db.session.commit()
    flash("Membre retiré du projet.", "succes")
    return redirect(url_for("projets.equipe", projet_id=projet.id))


@bp.route("/projets/<int:projet_id>/etiquettes", methods=["POST"])
@login_required
def creer_etiquette(projet_id):
    projet = projet_ou_404(projet_id, ecriture=True)
    nom = request.form.get("nom", "").strip()[:40]
    if nom and not Etiquette.query.filter_by(projet_id=projet.id, nom=nom).first():
        db.session.add(Etiquette(nom=nom, projet=projet,
                                 couleur=_couleur(request.form.get("couleur"))))
        db.session.commit()
        flash("Étiquette créée.", "succes")
    return redirect(url_for("projets.equipe", projet_id=projet.id))


@bp.route("/projets/<int:projet_id>/reglages", methods=["GET", "POST"])
@login_required
def reglages(projet_id):
    projet = projet_ou_404(projet_id, proprietaire=True)
    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        if not nom:
            flash("Le nom du projet est obligatoire.", "erreur")
        else:
            projet.nom = nom[:120]
            projet.description = request.form.get("description", "").strip()
            projet.couleur = _couleur(request.form.get("couleur"), projet.couleur)
            db.session.commit()
            flash("Projet mis à jour.", "succes")
        return redirect(url_for("projets.reglages", projet_id=projet.id))
    return render_template("reglages.html", **_contexte(projet, "reglages"))


@bp.route("/projets/<int:projet_id>/archiver", methods=["POST"])
@login_required
def archiver(projet_id):
    projet = projet_ou_404(projet_id, proprietaire=True)
    projet.archive = not projet.archive
    db.session.commit()
    flash("Projet archivé." if projet.archive else "Projet restauré.", "succes")
    return redirect(url_for("projets.liste"))


@bp.route("/projets/<int:projet_id>/supprimer", methods=["POST"])
@login_required
def supprimer(projet_id):
    projet = projet_ou_404(projet_id, proprietaire=True)
    if request.form.get("confirmation", "").strip() != projet.nom:
        flash("Saisissez le nom exact du projet pour confirmer.", "erreur")
        return redirect(url_for("projets.reglages", projet_id=projet.id))
    for tache in projet.taches:
        tache.bloquantes.clear()
    db.session.flush()
    db.session.delete(projet)
    db.session.commit()
    flash("Projet supprimé.", "succes")
    return redirect(url_for("projets.liste"))
