"""Métriques Prometheus exposées sur /metrics."""
import time

from flask import Response, g, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, Info, generate_latest
from sqlalchemy import text

INFO = Info("taskflow_application", "Informations sur l'application")
REQUETES = Counter("taskflow_http_requetes_total", "Requêtes HTTP",
                   ["methode", "route", "statut"])
DUREE = Histogram("taskflow_http_duree_secondes", "Temps de réponse", ["route"],
                  buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5))
PROJETS_CREES = Counter("taskflow_projets_crees_total", "Projets créés")
TACHES_CREEES = Counter("taskflow_taches_creees_total", "Tâches créées", ["priorite"])
TACHES_TERMINEES = Counter("taskflow_taches_terminees_total", "Tâches terminées")
CONNEXIONS = Counter("taskflow_connexions_total", "Connexions", ["resultat"])
BASE_DISPONIBLE = Gauge("taskflow_base_disponible", "1 si la base répond, sinon 0")
TACHES_PAR_STATUT = Gauge("taskflow_taches_par_statut", "Tâches en base par statut", ["statut"])

ROUTES_IGNOREES = ("/metrics", "/static")


def _route_courante():
    return request.url_rule.rule if request.url_rule else "inconnue"


def mettre_a_jour_jauges():
    from .models import STATUTS, Tache, db
    try:
        db.session.execute(text("SELECT 1"))
        BASE_DISPONIBLE.set(1)
    except Exception:
        db.session.rollback()
        BASE_DISPONIBLE.set(0)
        return
    for statut in STATUTS:
        TACHES_PAR_STATUT.labels(statut=statut).set(
            Tache.query.filter_by(statut=statut).count())


def init_app(app):
    INFO.info({"version": "2.0.0", "nom": app.config["NOM_APP"]})

    @app.before_request
    def _debut():
        g._debut_requete = time.perf_counter()

    @app.after_request
    def _fin(reponse):
        if request.path.startswith(ROUTES_IGNOREES):
            return reponse
        duree = time.perf_counter() - getattr(g, "_debut_requete", time.perf_counter())
        REQUETES.labels(request.method, _route_courante(), str(reponse.status_code)).inc()
        DUREE.labels(_route_courante()).observe(duree)
        return reponse

    @app.route("/metrics")
    def metriques():
        mettre_a_jour_jauges()
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
