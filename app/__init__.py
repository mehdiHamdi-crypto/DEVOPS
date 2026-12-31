import logging
import os
import time
from contextlib import contextmanager

import click
from flask import Flask, jsonify, render_template, request
from flask_login import LoginManager, current_user
from flask_migrate import Migrate, stamp, upgrade
from flask_wtf import CSRFProtect
from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError

from .config import Config
from .models import Notification, Utilisateur, db

login_manager = LoginManager()
login_manager.login_view = "auth.connexion"
login_manager.login_message = "Connectez-vous pour continuer."
csrf = CSRFProtect()
migrate = Migrate()
MIGRATIONS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "migrations")
REVISION_V1 = "0001_initial"


@login_manager.user_loader
def charger_utilisateur(user_id):
    return db.session.get(Utilisateur, int(user_id))


@contextmanager
def _verrou_migration():
    """Sur PostgreSQL, un seul réplica migre à la fois."""
    if db.engine.dialect.name != "postgresql":
        yield
        return
    with db.engine.connect() as connexion:
        connexion.execute(text("SELECT pg_advisory_lock(727001)"))
        try:
            yield
        finally:
            connexion.execute(text("SELECT pg_advisory_unlock(727001)"))


def migrer_base():
    tables = inspect(db.engine).get_table_names()
    if "utilisateurs" in tables and "alembic_version" not in tables:
        # Base créée par la version 1.0 (sans Alembic) : on la marque puis on migre.
        stamp(revision=REVISION_V1)
    upgrade()


def initialiser_base(app, tentatives=20, attente=2):
    from .seed import charger_donnees_demo
    for essai in range(1, tentatives + 1):
        try:
            with app.app_context():
                with _verrou_migration():
                    migrer_base()
                    if app.config["DONNEES_DEMO"]:
                        charger_donnees_demo()
            return
        except OperationalError:
            app.logger.warning("Base indisponible (essai %s/%s)", essai, tentatives)
            time.sleep(attente)
    raise RuntimeError("Impossible de joindre la base de données")


def _commandes(app):
    @app.cli.command("creer-admin")
    @click.argument("email")
    def creer_admin(email):
        """Donne les droits d'administration à un compte existant."""
        utilisateur = Utilisateur.query.filter_by(email=email.lower()).first()
        if utilisateur is None:
            raise click.ClickException("Aucun compte avec cet e-mail.")
        utilisateur.est_admin = True
        db.session.commit()
        click.echo(f"{utilisateur.email} est administrateur.")


def create_app(config_object=None):
    app = Flask(__name__)
    app.config.from_object(config_object or Config)
    logging.basicConfig(level=app.config["LOG_LEVEL"])
    db.init_app(app)
    migrate.init_app(app, db, directory=MIGRATIONS, render_as_batch=True)
    login_manager.init_app(app)
    csrf.init_app(app)
    from . import metrics
    metrics.init_app(app)
    from .vues import BLUEPRINTS
    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)
    _commandes(app)
    if not app.config.get("TESTING") and not os.getenv("SANS_INITIALISATION"):
        initialiser_base(app)

    @app.context_processor
    def _navigation():
        if not current_user.is_authenticated:
            return {}
        return {"nb_non_lues": Notification.query.filter_by(
            utilisateur_id=current_user.id, lue=False).count()}

    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def _erreur(erreur):
        messages = {403: "Vous n'avez pas accès à cette page.",
                    404: "Cette page n'existe pas.",
                    413: "Fichier trop volumineux (2 Mo maximum)."}
        if request.path.startswith("/api/"):
            return jsonify(erreur=messages[erreur.code]), erreur.code
        return render_template("erreur.html", code=erreur.code,
                               message=messages[erreur.code]), erreur.code

    @app.after_request
    def _entetes_securite(reponse):
        reponse.headers.setdefault("X-Content-Type-Options", "nosniff")
        reponse.headers.setdefault("X-Frame-Options", "DENY")
        reponse.headers.setdefault("Referrer-Policy", "same-origin")
        reponse.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "frame-ancestors 'none'; form-action 'self'; base-uri 'self'")
        return reponse

    app.logger.info("TaskFlow démarrée")
    return app
