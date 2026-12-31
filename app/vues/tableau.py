"""Tableau de bord, calendrier, recherche, notifications, rapports et santé."""
import csv
import io
from calendar import monthrange
from datetime import date

from flask import Blueprint, Response, jsonify, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import text

from ..models import Activite, Notification, Tache, db
from ..services import (activite_hebdomadaire, projets_accessibles,
                        rapport_productivite, statistiques)
from .commun import retour

bp = Blueprint("tableau", __name__)
NOMS_MOIS = ("Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet",
             "Août", "Septembre", "Octobre", "Novembre", "Décembre")


def _ids_projets():
    return [p.id for p in projets_accessibles(current_user)] or [0]


@bp.route("/tableau-de-bord")
@login_required
def tableau_de_bord():
    projets = projets_accessibles(current_user)
    ids = [p.id for p in projets] or [0]
    mes_taches = (Tache.query.filter(Tache.projet_id.in_(ids), Tache.statut != "terminee",
                                     Tache.assigne_id == current_user.id)
                  .order_by(Tache.echeance.is_(None), Tache.echeance).limit(8).all())
    activites = (Activite.query.filter(Activite.projet_id.in_(ids))
                 .order_by(Activite.cree_le.desc()).limit(8).all())
    stats = statistiques(current_user)
    return render_template("tableau_de_bord.html", projets=projets, mes_taches=mes_taches,
                           activites=activites, stats=stats, aujourd_hui=date.today(),
                           semaines=activite_hebdomadaire(ids))


@bp.route("/calendrier")
@login_required
def calendrier():
    aujourd_hui = date.today()
    annee = request.args.get("annee", aujourd_hui.year, type=int)
    annee = min(max(annee, 2000), 2100)
    mois = min(max(request.args.get("mois", aujourd_hui.month, type=int), 1), 12)
    premier = date(annee, mois, 1)
    jours = monthrange(annee, mois)[1]
    taches = (Tache.query.filter(Tache.projet_id.in_(_ids_projets()),
                                 Tache.echeance >= premier,
                                 Tache.echeance <= date(annee, mois, jours))
              .order_by(Tache.echeance).all())
    par_jour = {}
    for tache in taches:
        par_jour.setdefault(tache.echeance.day, []).append(tache)
    precedent = (annee - 1, 12) if mois == 1 else (annee, mois - 1)
    suivant = (annee + 1, 1) if mois == 12 else (annee, mois + 1)
    return render_template("calendrier.html", annee=annee, mois=mois,
                           nom_mois=NOMS_MOIS[mois - 1], jours=jours,
                           decalage=premier.weekday(), par_jour=par_jour,
                           aujourd_hui=aujourd_hui, precedent=precedent, suivant=suivant)


@bp.route("/recherche")
@login_required
def recherche():
    terme = request.args.get("q", "").strip()
    resultats = []
    if terme:
        resultats = (Tache.query.filter(
            Tache.projet_id.in_(_ids_projets()),
            db.or_(Tache.titre.icontains(terme, autoescape=True),
                   Tache.description.icontains(terme, autoescape=True)))
            .order_by(Tache.echeance.is_(None), Tache.echeance).limit(50).all())
    return render_template("recherche.html", terme=terme, resultats=resultats)


@bp.route("/notifications")
@login_required
def notifications():
    liste = (Notification.query.filter_by(utilisateur_id=current_user.id)
             .order_by(Notification.cree_le.desc()).limit(100).all())
    return render_template("notifications.html", notifications=liste)


@bp.route("/notifications/tout-lire", methods=["POST"])
@login_required
def tout_lire():
    Notification.query.filter_by(utilisateur_id=current_user.id, lue=False).update(
        {"lue": True})
    db.session.commit()
    return retour(url_for("tableau.notifications"))


@bp.route("/rapports")
@login_required
def rapports():
    ids = _ids_projets()
    activites = (Activite.query.filter(Activite.projet_id.in_(ids))
                 .order_by(Activite.cree_le.desc()).limit(30).all())
    return render_template("rapports.html", lignes=rapport_productivite(current_user),
                           activites=activites, semaines=activite_hebdomadaire(ids),
                           stats=statistiques(current_user))


def _cellule_sure(valeur):
    """Neutralise les formules qu'un tableur exécuterait à l'ouverture du CSV."""
    texte = str(valeur)
    return "'" + texte if texte.startswith(("=", "+", "-", "@", "\t", "\r")) else texte


@bp.route("/rapports/export.csv")
@login_required
def export_csv():
    sortie = io.StringIO()
    ecrivain = csv.writer(sortie, delimiter=";")
    ecrivain.writerow(["Projet", "Tâches", "Terminées", "En retard",
                       "Avancement %", "Haute priorité", "Heures estimées", "Heures passées"])
    for ligne in rapport_productivite(current_user):
        ecrivain.writerow([_cellule_sure(ligne[c]) for c in (
            "projet", "taches", "terminees", "en_retard", "avancement",
            "haute_priorite", "heures_estimees", "heures_passees")])
    # BOM UTF-8 : les accents s'affichent correctement dans Excel.
    return Response("\ufeff" + sortie.getvalue(), mimetype="text/csv", headers={
        "Content-Disposition": "attachment; filename=rapport-taskflow.csv"})


@bp.route("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        db.session.rollback()
        return jsonify(statut="erreur", base="indisponible"), 503
    return jsonify(statut="ok", base="disponible", date=date.today().isoformat())
