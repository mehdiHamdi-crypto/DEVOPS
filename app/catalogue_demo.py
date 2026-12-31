"""Catalogue de démonstration supplémentaire, sans écrasement des données."""
from datetime import date, datetime, timedelta

from .models import (Activite, Commentaire, Etiquette, MembreProjet, Projet,
                     SaisieTemps, Sprint, SousTache, Tache, Utilisateur, db)

CATALOGUE = [
    ("Portail étudiant", "#3976B8", "Portail de suivi des cours et des inscriptions.",
     ["Maquettes du portail", "Catalogue des cours", "Calendrier des cours",
      "Gestion des inscriptions", "Recherche des modules", "Tableau des résultats",
      "Tests du parcours étudiant", "Guide utilisateur", "Présentation du portail"]),
    ("Application de réservation", "#A35F9F", "Réservation des salles et suivi des disponibilités.",
     ["Analyse des besoins", "Modèle des salles", "Calendrier des disponibilités",
      "Formulaire de réservation", "Historique des réservations", "Vue mobile",
      "Gestion des annulations", "Tests de concurrence", "Documentation utilisateur"]),
    ("Observatoire des ventes", "#168574", "Indicateurs commerciaux et rapports de ventes.",
     ["Importer les ventes", "Définir les indicateurs", "Graphique mensuel",
      "Filtres par région", "Export des rapports", "Comparaison des périodes",
      "Validation des totaux", "Guide des analystes", "Revue des résultats"]),
    ("Site événementiel", "#C07835", "Organisation des événements et suivi des participants.",
     ["Identité visuelle", "Page des événements", "Liste des participants",
      "Formulaire d'inscription", "Programme des sessions", "Vue des organisateurs",
      "Tests sur mobile", "Préparer les contenus", "Recette finale"]),
]


def remplir_catalogue():
    """Ajoute les exemples manquants au compte de démonstration existant."""
    owner = Utilisateur.query.filter_by(email="mehdi@taskflow.local").first()
    colleague = Utilisateur.query.filter_by(email="amine@taskflow.local").first()
    if owner is None or colleague is None:
        raise ValueError("Les comptes de démonstration TaskFlow sont requis.")
    total = 0
    today = date.today()
    for index, (name, color, description, titles) in enumerate(CATALOGUE):
        if Projet.query.filter_by(nom=name, proprietaire_id=owner.id).first():
            continue
        project = Projet(nom=name, couleur=color, description=description, proprietaire=owner)
        db.session.add(project)
        db.session.flush()
        db.session.add(MembreProjet(projet=project, utilisateur=colleague, role="editeur"))
        tags = [Etiquette(nom=n, couleur=c, projet=project) for n, c in
                [("Conception", "#3976B8"), ("Développement", "#168574"),
                 ("Validation", "#A35F9F")]]
        past = Sprint(nom="Sprint 1", objectif="Conception et premières livraisons",
                      debut=today - timedelta(days=21), fin=today - timedelta(days=8),
                      statut="termine", projet=project)
        active = Sprint(nom="Sprint 2", objectif="Finaliser les fonctionnalités principales",
                        debut=today - timedelta(days=7), fin=today + timedelta(days=6),
                        statut="actif", projet=project)
        db.session.add_all(tags + [past, active])
        tasks = []
        for n, title in enumerate(titles):
            status = "terminee" if n < 3 else "en_cours" if n < 6 else "a_faire"
            assignee = owner if n % 2 == 0 else colleague
            task = Tache(titre=title, description=f"{title} pour le projet {name}.",
                         statut=status, priorite=("haute", "moyenne", "basse")[n % 3],
                         echeance=today + timedelta(days=n - 4 + index % 2),
                         assigne=assignee, projet=project, sprint=past if n < 3 else active,
                         estimation_h=float(2 + n % 4), position=n,
                         terminee_le=datetime.now() - timedelta(days=6 - n)
                         if status == "terminee" else None)
            task.etiquettes.append(tags[min(n // 3, 2)])
            db.session.add(task)
            tasks.append(task)
            if status != "a_faire":
                db.session.add(SaisieTemps(tache=task, utilisateur=assignee,
                                           minutes=60 + 30 * (n % 4),
                                           jour=today - timedelta(days=6 - n),
                                           note="Travail de réalisation"))
        db.session.add_all([
            SousTache(titre="Préparer les éléments", tache=tasks[3], faite=True),
            SousTache(titre="Valider avec l’équipe", tache=tasks[3]),
            Commentaire(texte="La première version est prête pour la revue.",
                        tache=tasks[4], auteur=colleague),
            Activite(action="projet_cree", detail=name, projet=project, acteur=owner,
                     cree_le=datetime.now() - timedelta(days=21)),
            Activite(action="commentaire", detail=titles[4], projet=project, acteur=colleague,
                     cree_le=datetime.now() - timedelta(hours=index + 1)),
        ])
        tasks[6].bloquantes.append(tasks[4])
        total += len(tasks)
    db.session.commit()
    return total
