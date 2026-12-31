"""Sprints et graphique burndown."""
from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import Sprint, db
from ..services import (ErreurTache, burndown, changer_statut_sprint, creer_sprint,
                        enregistrer_activite, lire_date, role_dans_projet)
from .commun import projet_ou_404

bp = Blueprint("sprints", __name__)


def _sprint(sprint_id):
    sprint = db.session.get(Sprint, sprint_id)
    if sprint is None:
        abort(404)
    projet_ou_404(sprint.projet_id, ecriture=True)
    return sprint


def _page(projet_id):
    return redirect(url_for("sprints.liste", projet_id=projet_id))


@bp.route("/projets/<int:projet_id>/sprints")
@login_required
def liste(projet_id):
    projet = projet_ou_404(projet_id)
    choisi_id = request.args.get("sprint", type=int)
    choisi = (next((s for s in projet.sprints if s.id == choisi_id), None)
              or next((s for s in projet.sprints if s.statut == "actif"), None)
              or (projet.sprints[-1] if projet.sprints else None))
    return render_template("sprints.html", projet=projet, onglet="sprints",
                           role=role_dans_projet(current_user, projet), choisi=choisi,
                           courbe=burndown(choisi) if choisi else None,
                           aujourd_hui=date.today(), dans_deux_semaines=date.today()
                           + timedelta(days=13))


@bp.route("/projets/<int:projet_id>/sprints", methods=["POST"])
@login_required
def creer(projet_id):
    projet = projet_ou_404(projet_id, ecriture=True)
    try:
        sprint = creer_sprint(projet, request.form.get("nom"),
                              lire_date(request.form.get("debut")),
                              lire_date(request.form.get("fin")),
                              request.form.get("objectif"))
        enregistrer_activite("sprint_cree", sprint.nom, projet, current_user)
        flash("Sprint créé.", "succes")
    except ErreurTache as erreur:
        flash(str(erreur), "erreur")
    return _page(projet.id)


@bp.route("/sprints/<int:sprint_id>/statut", methods=["POST"])
@login_required
def statut(sprint_id):
    sprint = _sprint(sprint_id)
    try:
        changer_statut_sprint(sprint, request.form.get("statut"))
    except ErreurTache as erreur:
        flash(str(erreur), "erreur")
    return _page(sprint.projet_id)


@bp.route("/sprints/<int:sprint_id>/supprimer", methods=["POST"])
@login_required
def supprimer(sprint_id):
    sprint = _sprint(sprint_id)
    projet_id = sprint.projet_id
    for tache in list(sprint.taches):
        tache.sprint = None
    db.session.delete(sprint)
    db.session.commit()
    flash("Sprint supprimé. Ses tâches sont conservées.", "succes")
    return _page(projet_id)
