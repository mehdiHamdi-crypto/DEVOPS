"""Fiche tâche : édition, sous-tâches, commentaires, temps, fichiers, dépendances."""
import io

from flask import (Blueprint, abort, flash, jsonify, redirect, render_template,
                   request, send_file, url_for)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ..models import (LIBELLES_PRIORITE, LIBELLES_STATUT, Commentaire, Etiquette,
                      PieceJointe, SaisieTemps, SousTache, Tache, db)
from ..services import (ErreurTache, ajouter_dependance, changer_statut,
                        enregistrer_activite, lire_date, lire_heures, membres_du_projet,
                        notifier, role_dans_projet, supprimer_tache)
from .commun import retour, tache_ou_404

bp = Blueprint("taches", __name__)
TAILLE_MAX = 2 * 1024 * 1024
EXTENSIONS = {"png", "jpg", "jpeg", "gif", "pdf", "txt", "md", "csv", "zip",
              "docx", "xlsx", "pptx"}


def _fiche(tache):
    return url_for("taches.detail", tache_id=tache.id)


@bp.route("/taches/<int:tache_id>")
@login_required
def detail(tache_id):
    tache = tache_ou_404(tache_id)
    candidates = [t for t in tache.projet.taches
                  if t.id != tache.id and t not in tache.bloquantes]
    return render_template("tache.html", tache=tache, projet=tache.projet,
                           role=role_dans_projet(current_user, tache.projet),
                           membres=membres_du_projet(tache.projet), candidates=candidates,
                           libelles_statut=LIBELLES_STATUT,
                           libelles_priorite=LIBELLES_PRIORITE)


@bp.route("/taches/<int:tache_id>/modifier", methods=["POST"])
@login_required
def modifier(tache_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    titre = request.form.get("titre", "").strip()
    priorite = request.form.get("priorite", "")
    try:
        if not titre or priorite not in LIBELLES_PRIORITE:
            raise ErreurTache("Titre et priorité valides obligatoires.")
        echeance = lire_date(request.form.get("echeance"))
        estimation = lire_heures(request.form.get("estimation_h"))
    except ErreurTache as erreur:
        flash(str(erreur), "erreur")
        return redirect(_fiche(tache))
    assigne_id = request.form.get("assigne_id", type=int)
    assigne = next((u for u in membres_du_projet(tache.projet) if u.id == assigne_id), None)
    nouvelle_assignation = assigne and assigne != tache.assigne
    sprint_id = request.form.get("sprint_id", type=int)
    tache.titre = titre[:160]
    tache.description = request.form.get("description", "").strip()
    tache.priorite = priorite
    tache.echeance = echeance
    tache.estimation_h = estimation
    tache.assigne = assigne
    tache.sprint = next((s for s in tache.projet.sprints if s.id == sprint_id), None)
    db.session.commit()
    enregistrer_activite("tache_modifiee", tache.titre, tache.projet, current_user)
    if nouvelle_assignation and assigne.id != current_user.id:
        notifier(assigne, "Nouvelle tâche assignée",
                 f"{current_user.nom} vous a assigné « {tache.titre} ».")
    flash("Tâche enregistrée.", "succes")
    return redirect(_fiche(tache))


@bp.route("/taches/<int:tache_id>/statut", methods=["POST"])
@login_required
def statut(tache_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    try:
        changer_statut(tache, request.form.get("statut", ""))
        enregistrer_activite("statut_modifie", f"{tache.titre} → {tache.libelle_statut}",
                             tache.projet, current_user)
    except ErreurTache as erreur:
        flash(str(erreur), "erreur")
    return retour(url_for("projets.kanban", projet_id=tache.projet_id))


@bp.route("/taches/<int:tache_id>/deplacer", methods=["POST"])
@login_required
def deplacer(tache_id):
    """Glisser-déposer du Kanban : nouveau statut et ordre de la colonne."""
    tache = tache_ou_404(tache_id, ecriture=True)
    donnees = request.get_json(silent=True)
    if not isinstance(donnees, dict):
        return jsonify(erreur="Données invalides"), 400
    ancien = tache.statut
    try:
        changer_statut(tache, donnees.get("statut"))
    except ErreurTache as erreur:
        return jsonify(erreur=str(erreur)), 400
    ordre = donnees.get("ordre")
    if isinstance(ordre, list):
        par_id = {t.id: t for t in tache.projet.taches}
        for position, identifiant in enumerate(ordre):
            if isinstance(identifiant, int) and identifiant in par_id:
                par_id[identifiant].position = position
        db.session.commit()
    if ancien != tache.statut:
        enregistrer_activite("statut_modifie", f"{tache.titre} → {tache.libelle_statut}",
                             tache.projet, current_user)
    return jsonify(tache=tache.vers_dict(), avancement=tache.projet.avancement)


@bp.route("/taches/<int:tache_id>/supprimer", methods=["POST"])
@login_required
def supprimer(tache_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    projet_id = tache.projet_id
    supprimer_tache(tache, current_user)
    flash("Tâche supprimée.", "succes")
    return redirect(url_for("projets.kanban", projet_id=projet_id))


@bp.route("/taches/<int:tache_id>/etiquettes/<int:etiquette_id>", methods=["POST"])
@login_required
def basculer_etiquette(tache_id, etiquette_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    etiquette = db.session.get(Etiquette, etiquette_id)
    if etiquette and etiquette.projet_id == tache.projet_id:
        if etiquette in tache.etiquettes:
            tache.etiquettes.remove(etiquette)
        else:
            tache.etiquettes.append(etiquette)
        db.session.commit()
    return redirect(_fiche(tache))


@bp.route("/taches/<int:tache_id>/commentaires", methods=["POST"])
@login_required
def commenter(tache_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    texte = request.form.get("texte", "").strip()
    if texte:
        db.session.add(Commentaire(texte=texte[:2000], tache=tache, auteur=current_user))
        db.session.commit()
        enregistrer_activite("commentaire", tache.titre, tache.projet, current_user)
        if tache.assigne and tache.assigne.id != current_user.id:
            notifier(tache.assigne, "Nouveau commentaire",
                     f"{current_user.nom} a commenté « {tache.titre} ».")
    return redirect(_fiche(tache))


@bp.route("/taches/<int:tache_id>/sous-taches", methods=["POST"])
@login_required
def ajouter_sous_tache(tache_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    titre = request.form.get("titre", "").strip()
    if titre:
        db.session.add(SousTache(titre=titre[:160], tache=tache))
        db.session.commit()
    return redirect(_fiche(tache))


@bp.route("/sous-taches/<int:sous_tache_id>/basculer", methods=["POST"])
@login_required
def basculer_sous_tache(sous_tache_id):
    sous_tache = db.session.get(SousTache, sous_tache_id)
    if sous_tache is None:
        abort(404)
    tache = tache_ou_404(sous_tache.tache_id, ecriture=True)
    sous_tache.faite = not sous_tache.faite
    db.session.commit()
    return redirect(_fiche(tache))


@bp.route("/taches/<int:tache_id>/temps", methods=["POST"])
@login_required
def saisir_temps(tache_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    minutes = request.form.get("minutes", type=int)
    try:
        jour = lire_date(request.form.get("jour"))
    except ErreurTache as erreur:
        flash(str(erreur), "erreur")
        return redirect(_fiche(tache))
    if not minutes or not 1 <= minutes <= 1440:
        flash("La durée doit être comprise entre 1 et 1440 minutes.", "erreur")
    else:
        saisie = SaisieTemps(tache=tache, utilisateur=current_user, minutes=minutes,
                             note=request.form.get("note", "").strip()[:160])
        if jour:
            saisie.jour = jour
        db.session.add(saisie)
        db.session.commit()
        flash("Temps enregistré.", "succes")
    return redirect(_fiche(tache))


@bp.route("/taches/<int:tache_id>/dependances", methods=["POST"])
@login_required
def ajouter_blocage(tache_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    bloquante = db.session.get(Tache, request.form.get("bloquante_id", 0, type=int))
    try:
        ajouter_dependance(tache, bloquante)
    except ErreurTache as erreur:
        flash(str(erreur), "erreur")
    return redirect(_fiche(tache))


@bp.route("/taches/<int:tache_id>/dependances/<int:bloquante_id>/retirer", methods=["POST"])
@login_required
def retirer_blocage(tache_id, bloquante_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    tache.bloquantes = [t for t in tache.bloquantes if t.id != bloquante_id]
    db.session.commit()
    return redirect(_fiche(tache))


@bp.route("/taches/<int:tache_id>/fichiers", methods=["POST"])
@login_required
def joindre(tache_id):
    tache = tache_ou_404(tache_id, ecriture=True)
    fichier = request.files.get("fichier")
    nom = secure_filename(fichier.filename or "") if fichier else ""
    extension = nom.rsplit(".", 1)[-1].lower() if "." in nom else ""
    if extension not in EXTENSIONS:
        flash("Type de fichier non autorisé.", "erreur")
        return redirect(_fiche(tache))
    contenu = fichier.read(TAILLE_MAX + 1)
    if not contenu or len(contenu) > TAILLE_MAX:
        flash("Le fichier doit faire entre 1 octet et 2 Mo.", "erreur")
    else:
        db.session.add(PieceJointe(nom=nom[-160:], taille=len(contenu), contenu=contenu,
                                   tache=tache, auteur=current_user))
        db.session.commit()
        enregistrer_activite("fichier_ajoute", nom, tache.projet, current_user)
        flash("Fichier ajouté.", "succes")
    return redirect(_fiche(tache))


@bp.route("/fichiers/<int:fichier_id>")
@login_required
def telecharger(fichier_id):
    piece = db.session.get(PieceJointe, fichier_id)
    if piece is None:
        abort(404)
    tache_ou_404(piece.tache_id)
    # Toujours en téléchargement : aucun contenu n'est interprété par le navigateur.
    return send_file(io.BytesIO(piece.contenu), as_attachment=True,
                     download_name=piece.nom, mimetype="application/octet-stream")


@bp.route("/fichiers/<int:fichier_id>/supprimer", methods=["POST"])
@login_required
def supprimer_fichier(fichier_id):
    piece = db.session.get(PieceJointe, fichier_id)
    if piece is None:
        abort(404)
    tache = tache_ou_404(piece.tache_id, ecriture=True)
    db.session.delete(piece)
    db.session.commit()
    return redirect(_fiche(tache))
