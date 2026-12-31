"""Données de démonstration, chargées une seule fois."""
from datetime import date, datetime, timedelta

from .models import Projet, SaisieTemps, Sprint, Tache, Utilisateur, db


def charger_donnees_demo():
    if Utilisateur.query.first():
        return
    mehdi = Utilisateur(nom="Mehdi Hamdi", email="mehdi@taskflow.local",
                        poste="Développeur", est_admin=True)
    mehdi.definir_mot_de_passe("Mehdi123!")
    amine = Utilisateur(nom="Amine Kerroumi", email="amine@taskflow.local",
                        poste="Ingénieur DevOps")
    amine.definir_mot_de_passe("Amine123!")
    db.session.add_all([mehdi, amine])
    db.session.flush()

    projet = Projet(nom="Déploiement automatisé", proprietaire=mehdi,
                    description="Mettre en place la chaîne CI/CD du projet.")
    db.session.add(projet)
    db.session.flush()
    exemples = [
        ("Concevoir le modèle de données", "terminee", "haute", -2, mehdi),
        ("Créer les pages des tâches", "en_cours", "haute", 1, mehdi),
        ("Écrire le Dockerfile", "terminee", "moyenne", -1, amine),
        ("Configurer GitHub Actions", "en_cours", "haute", 2, amine),
        ("Préparer la démonstration", "a_faire", "moyenne", 5, amine),
        ("Relire le rapport", "a_faire", "basse", 7, mehdi),
    ]
    for titre, statut, priorite, jours, assigne in exemples:
        db.session.add(Tache(titre=titre, statut=statut, priorite=priorite,
                             echeance=date.today() + timedelta(days=jours),
                             projet=projet, assigne=assigne))
    db.session.commit()
    enrichir_demo()
    planifier_demo(projet)
    from .catalogue_demo import remplir_catalogue
    remplir_catalogue()


def enrichir_demo():
    """Équipe, étiquettes, commentaires, sous-tâches et notifications de démo."""
    from .models import (Activite, Commentaire, Etiquette, MembreProjet,
                         Notification, Projet, SousTache, Utilisateur)
    projet = Projet.query.first()
    mehdi = Utilisateur.query.filter_by(email="mehdi@taskflow.local").first()
    amine = Utilisateur.query.filter_by(email="amine@taskflow.local").first()
    if not projet or projet.membres:
        return
    db.session.add(MembreProjet(projet=projet, utilisateur=amine, role="editeur"))
    etiquettes = {}
    for nom, couleur in [("DevOps", "#7C3AED"), ("Urgent", "#BE185D"),
                         ("Documentation", "#059669")]:
        etiquettes[nom] = Etiquette(nom=nom, couleur=couleur, projet=projet)
        db.session.add(etiquettes[nom])
    db.session.flush()
    for tache in projet.taches:
        if "GitHub" in tache.titre or "Docker" in tache.titre:
            tache.etiquettes.append(etiquettes["DevOps"])
        if tache.priorite == "haute":
            tache.etiquettes.append(etiquettes["Urgent"])
        if "rapport" in tache.titre.lower():
            tache.etiquettes.append(etiquettes["Documentation"])
    tache_ci = next((t for t in projet.taches if "GitHub" in t.titre), None)
    if tache_ci:
        db.session.add_all([
            Commentaire(texte="Le pipeline est vert, je publie l'image sur GHCR.",
                        tache=tache_ci, auteur=amine),
            Commentaire(texte="Parfait, je prépare les captures pour la soutenance.",
                        tache=tache_ci, auteur=mehdi),
            SousTache(titre="Lint et tests", faite=True, tache=tache_ci),
            SousTache(titre="Scan Trivy", faite=True, tache=tache_ci),
            SousTache(titre="Déploiement SSH", faite=False, tache=tache_ci),
        ])
    db.session.add_all([
        Notification(utilisateur=mehdi, titre="Bienvenue sur TaskFlow",
                     message="Votre tableau de bord regroupe projets, tâches et échéances."),
        Notification(utilisateur=amine, titre="Invitation à un projet",
                     message="Mehdi Hamdi vous a ajouté au projet « Déploiement automatisé »."),
        Activite(action="projet_cree", detail=projet.nom, projet=projet, acteur=mehdi),
        Activite(action="membre_ajoute", detail=amine.email, projet=projet, acteur=mehdi),
    ])
    db.session.commit()


def planifier_demo(projet):
    """Sprint en cours, estimations, temps passé et dépendance de démonstration."""
    sprint = Sprint(nom="Sprint 1", objectif="Livrer la chaîne CI/CD", projet=projet,
                    debut=date.today() - timedelta(days=8),
                    fin=date.today() + timedelta(days=5), statut="actif")
    db.session.add(sprint)
    for index, tache in enumerate(projet.taches):
        tache.sprint = sprint
        tache.estimation_h = (8, 12, 4, 10, 3, 2)[index % 6]
        if tache.statut == "terminee":
            tache.terminee_le = datetime.now() - timedelta(days=5 - index)
        if tache.statut != "a_faire":
            db.session.add(SaisieTemps(tache=tache, utilisateur=tache.assigne,
                                       minutes=90 + 30 * index, note="Réalisation"))
    par_titre = {t.titre: t for t in projet.taches}
    par_titre["Préparer la démonstration"].bloquantes.append(
        par_titre["Configurer GitHub Actions"])
    db.session.commit()

