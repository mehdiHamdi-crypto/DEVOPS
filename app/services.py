"""Règles métier : création, changement de statut et statistiques."""
from datetime import date, datetime, timedelta

from . import metrics
from .models import (PRIORITES, STATUTS, STATUTS_SPRINT, Activite, MembreProjet,
                     Notification, Projet, Sprint, Tache, db)


class ErreurTache(ValueError):
    pass


def creer_projet(utilisateur, nom, description="", couleur="#A3472B"):
    nom = (nom or "").strip()
    if not nom:
        raise ErreurTache("Le nom du projet est obligatoire.")
    projet = Projet(nom=nom[:120], description=(description or "").strip(),
                    couleur=couleur or "#A3472B", proprietaire=utilisateur)
    db.session.add(projet)
    db.session.commit()
    metrics.PROJETS_CREES.inc()
    return projet


def creer_tache(projet, titre, description="", priorite="moyenne",
                echeance=None, assigne=None):
    titre = (titre or "").strip()
    if not titre:
        raise ErreurTache("Le titre de la tâche est obligatoire.")
    if priorite not in PRIORITES:
        raise ErreurTache("Priorité invalide.")
    tache = Tache(titre=titre[:160], description=(description or "").strip(),
                  priorite=priorite, echeance=echeance, projet=projet, assigne=assigne)
    db.session.add(tache)
    db.session.commit()
    metrics.TACHES_CREEES.labels(priorite=priorite).inc()
    return tache


def changer_statut(tache, statut):
    if statut not in STATUTS:
        raise ErreurTache("Statut invalide.")
    if statut == tache.statut:
        return tache
    tache.statut = statut
    tache.terminee_le = datetime.now() if statut == "terminee" else None
    db.session.commit()
    if statut == "terminee":
        metrics.TACHES_TERMINEES.inc()
    return tache


def statistiques(utilisateur):
    projet_ids = [p.id for p in projets_accessibles(utilisateur)]
    taches = Tache.query.filter(Tache.projet_id.in_(projet_ids)).all() if projet_ids else []
    total = len(taches)
    terminees = sum(1 for t in taches if t.statut == "terminee")
    return {
        "projets": len(projet_ids),
        "taches": total,
        "a_faire": sum(1 for t in taches if t.statut == "a_faire"),
        "en_cours": sum(1 for t in taches if t.statut == "en_cours"),
        "terminees": terminees,
        "en_retard": sum(1 for t in taches if t.en_retard),
        "avancement": round(100 * terminees / total) if total else 0,
        "echeance_proche": sum(
            1 for t in taches
            if t.echeance and t.statut != "terminee" and 0 <= (t.echeance - date.today()).days <= 3
        ),
    }


def projets_accessibles(utilisateur, archives=False):
    """Projets dont l'utilisateur est propriétaire ou membre invité."""
    ids_membres = [m.projet_id for m in MembreProjet.query.filter_by(
        utilisateur_id=utilisateur.id).all()]
    return Projet.query.filter(
        db.or_(Projet.proprietaire_id == utilisateur.id,
               Projet.id.in_(ids_membres or [0])),
        Projet.archive.is_(archives)).order_by(Projet.id).all()


def role_dans_projet(utilisateur, projet):
    if projet.proprietaire_id == utilisateur.id:
        return "proprietaire"
    membre = MembreProjet.query.filter_by(
        projet_id=projet.id, utilisateur_id=utilisateur.id).first()
    return membre.role if membre else None


def enregistrer_activite(action, detail="", projet=None, acteur=None):
    db.session.add(Activite(action=action, detail=detail[:255],
                            projet=projet, acteur=acteur))
    db.session.commit()


def notifier(utilisateur, titre, message=""):
    if utilisateur is None:
        return None
    notification = Notification(utilisateur=utilisateur, titre=titre, message=message)
    db.session.add(notification)
    db.session.commit()
    return notification


def rapport_productivite(utilisateur):
    """Synthèse par projet et par priorité, pour la page Rapports et l'export CSV."""
    lignes = []
    for projet in projets_accessibles(utilisateur):
        total = len(projet.taches)
        terminees = sum(1 for t in projet.taches if t.statut == "terminee")
        lignes.append({
            "projet": projet.nom,
            "taches": total,
            "terminees": terminees,
            "en_retard": sum(1 for t in projet.taches if t.en_retard),
            "avancement": projet.avancement,
            "haute_priorite": sum(1 for t in projet.taches if t.priorite == "haute"),
            "heures_estimees": round(sum(t.estimation_h or 0 for t in projet.taches), 2),
            "heures_passees": round(sum(t.temps_passe_h for t in projet.taches), 2),
        })
    return lignes


def journaliser_suppression(tache, acteur):
    enregistrer_activite("tache_supprimee", tache.titre, tache.projet, acteur)


def supprimer_tache(tache, acteur):
    journaliser_suppression(tache, acteur)
    tache.bloquantes.clear()
    tache.bloque.clear()
    db.session.delete(tache)
    db.session.commit()


def membres_du_projet(projet):
    """Propriétaire puis membres invités : seules personnes assignables."""
    return [projet.proprietaire] + [m.utilisateur for m in projet.membres]


def lire_date(valeur):
    if not valeur:
        return None
    try:
        return datetime.strptime(valeur, "%Y-%m-%d").date()
    except ValueError:
        raise ErreurTache("Date invalide.") from None


def lire_heures(valeur):
    if not (valeur or "").strip():
        return None
    try:
        heures = float(valeur.replace(",", "."))
    except ValueError:
        raise ErreurTache("Estimation invalide.") from None
    if not 0 <= heures <= 1000:
        raise ErreurTache("L'estimation doit être comprise entre 0 et 1000 heures.")
    return heures


def _depend_de(tache, cible):
    """Vrai si `tache` dépend, directement ou non, de `cible`."""
    a_voir, vues = list(tache.bloquantes), set()
    while a_voir:
        courante = a_voir.pop()
        if courante.id == cible.id:
            return True
        if courante.id not in vues:
            vues.add(courante.id)
            a_voir.extend(courante.bloquantes)
    return False


def ajouter_dependance(tache, bloquante):
    if bloquante is None or bloquante.projet_id != tache.projet_id:
        raise ErreurTache("La tâche bloquante doit appartenir au même projet.")
    if bloquante.id == tache.id or _depend_de(bloquante, tache):
        raise ErreurTache("Dépendance circulaire impossible.")
    if bloquante not in tache.bloquantes:
        tache.bloquantes.append(bloquante)
        db.session.commit()


def creer_sprint(projet, nom, debut, fin, objectif=""):
    nom = (nom or "").strip()
    if not nom or not debut or not fin:
        raise ErreurTache("Nom, date de début et date de fin sont obligatoires.")
    if fin < debut or (fin - debut).days > 90:
        raise ErreurTache("Un sprint dure entre 1 et 90 jours.")
    sprint = Sprint(nom=nom[:80], objectif=(objectif or "").strip()[:255],
                    debut=debut, fin=fin, projet=projet)
    db.session.add(sprint)
    db.session.commit()
    return sprint


def changer_statut_sprint(sprint, statut):
    if statut not in STATUTS_SPRINT:
        raise ErreurTache("Statut de sprint invalide.")
    if statut == "actif" and Sprint.query.filter(
            Sprint.projet_id == sprint.projet_id, Sprint.statut == "actif",
            Sprint.id != sprint.id).first():
        raise ErreurTache("Un autre sprint est déjà en cours sur ce projet.")
    sprint.statut = statut
    db.session.commit()


def burndown(sprint):
    """Tâches restantes par jour : courbe idéale et courbe réelle."""
    jours = [sprint.debut + timedelta(days=i)
             for i in range((sprint.fin - sprint.debut).days + 1)]
    total = len(sprint.taches)
    pas = total / max(len(jours) - 1, 1)
    ideal = [round(total - pas * i, 2) for i in range(len(jours))]
    reel = [total - sum(1 for t in sprint.taches
                        if t.terminee_le and t.terminee_le.date() <= jour)
            for jour in jours if jour <= date.today()]
    return {"jours": jours, "ideal": ideal, "reel": reel, "total": total}


def activite_hebdomadaire(projet_ids, semaines=8):
    """Nombre de tâches terminées par semaine sur les dernières semaines."""
    lundi = date.today() - timedelta(days=date.today().weekday())
    debuts = [lundi - timedelta(weeks=i) for i in range(semaines - 1, -1, -1)]
    terminees = Tache.query.filter(Tache.projet_id.in_(projet_ids or [0]),
                                   Tache.terminee_le.isnot(None)).all()
    return [{"libelle": debut.strftime("%d/%m"),
             "valeur": sum(1 for t in terminees
                           if debut <= t.terminee_le.date() < debut + timedelta(weeks=1))}
            for debut in debuts]
