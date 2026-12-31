"""Worker de fond : rappels d'échéance, notifications et e-mails.

Lancé comme service séparé dans Docker Compose :
    python -m app.worker
Il tourne en boucle, crée une notification pour chaque tâche qui arrive
à échéance sous 24 h (ou en retard), et envoie un e-mail via SMTP si
SMTP_HOST est défini (Mailpit en développement).
"""
import logging
import os
import time
from datetime import date, datetime, timedelta

from . import create_app
from .courriel import envoyer_email
from .models import Notification, Tache, db
from .services import notifier

logger = logging.getLogger("taskflow.worker")


def rappels_echeance():
    """Crée les notifications d'échéance ; renvoie le nombre créé."""
    demain = date.today() + timedelta(days=1)
    taches = Tache.query.filter(
        Tache.echeance.isnot(None), Tache.echeance <= demain,
        Tache.statut != "terminee", Tache.assigne_id.isnot(None),
        Tache.projet.has(archive=False)).all()
    crees = 0
    for tache in taches:
        titre = f"Échéance proche : {tache.titre}"
        deja = Notification.query.filter_by(
            utilisateur_id=tache.assigne_id, titre=titre).filter(
            Notification.cree_le >= _debut_journee()).first()
        if deja:
            continue
        notifier(tache.assigne, titre,
                 f"La tâche « {tache.titre} » du projet « {tache.projet.nom} » "
                 f"arrive à échéance le {tache.echeance.strftime('%d/%m/%Y')}.")
        try:
            envoyer_email(tache.assigne.email, titre,
                          f"Bonjour {tache.assigne.nom},\n\n"
                          f"La tâche « {tache.titre} » arrive à échéance le "
                          f"{tache.echeance.strftime('%d/%m/%Y')}.\n\nTaskFlow")
        except Exception:
            logger.exception("Envoi d'e-mail impossible pour %s", tache.assigne.email)
        crees += 1
    return crees


def _debut_journee():
    return datetime.combine(date.today(), datetime.min.time())


def main():
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    app = create_app()
    intervalle = int(os.getenv("WORKER_INTERVALLE", "3600"))
    logger.info("Worker démarré, vérification toutes les %s s", intervalle)
    while True:
        with app.app_context():
            try:
                nombre = rappels_echeance()
                logger.info("%s rappel(s) créé(s)", nombre)
            except Exception:
                db.session.rollback()
                logger.exception("Erreur pendant les rappels")
        time.sleep(intervalle)


if __name__ == "__main__":
    main()
