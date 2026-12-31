from datetime import date, datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

STATUTS = ("a_faire", "en_cours", "terminee")
LIBELLES_STATUT = {"a_faire": "À faire", "en_cours": "En cours", "terminee": "Terminée"}
PRIORITES = ("basse", "moyenne", "haute")
LIBELLES_PRIORITE = {"basse": "Basse", "moyenne": "Moyenne", "haute": "Haute"}


class Utilisateur(UserMixin, db.Model):
    __tablename__ = "utilisateurs"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, index=True, nullable=False)
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)
    cree_le = db.Column(db.DateTime, default=datetime.now)
    poste = db.Column(db.String(80), default="")
    est_admin = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    actif = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())

    projets = db.relationship("Projet", back_populates="proprietaire", cascade="all, delete-orphan")
    taches_assignees = db.relationship("Tache", back_populates="assigne")

    @property
    def is_active(self):
        return self.actif

    @property
    def initiales(self):
        return "".join(mot[0] for mot in self.nom.split()[:2]).upper() or "?"

    def definir_mot_de_passe(self, mot_de_passe):
        self.mot_de_passe_hash = generate_password_hash(mot_de_passe)

    def verifier_mot_de_passe(self, mot_de_passe):
        return check_password_hash(self.mot_de_passe_hash, mot_de_passe)


class Projet(db.Model):
    __tablename__ = "projets"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, default="")
    couleur = db.Column(db.String(7), default="#A3472B")
    proprietaire_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=False)
    cree_le = db.Column(db.DateTime, default=datetime.now)

    archive = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    proprietaire = db.relationship("Utilisateur", back_populates="projets")
    taches = db.relationship("Tache", back_populates="projet", cascade="all, delete-orphan")

    @property
    def avancement(self):
        if not self.taches:
            return 0
        terminees = sum(1 for t in self.taches if t.statut == "terminee")
        return round(100 * terminees / len(self.taches))


class Tache(db.Model):
    __tablename__ = "taches"

    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="")
    statut = db.Column(db.String(20), nullable=False, default="a_faire", index=True)
    priorite = db.Column(db.String(20), nullable=False, default="moyenne")
    echeance = db.Column(db.Date, nullable=True, index=True)
    projet_id = db.Column(db.Integer, db.ForeignKey("projets.id"), nullable=False)
    assigne_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=True)
    cree_le = db.Column(db.DateTime, default=datetime.now)
    terminee_le = db.Column(db.DateTime, nullable=True)
    position = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    estimation_h = db.Column(db.Float, nullable=True)
    sprint_id = db.Column(db.Integer, db.ForeignKey("sprints.id", name="fk_taches_sprint"),
                          nullable=True, index=True)

    projet = db.relationship("Projet", back_populates="taches")
    assigne = db.relationship("Utilisateur", back_populates="taches_assignees")

    @property
    def libelle_statut(self):
        return LIBELLES_STATUT.get(self.statut, self.statut)

    @property
    def libelle_priorite(self):
        return LIBELLES_PRIORITE.get(self.priorite, self.priorite)

    @property
    def temps_passe_h(self):
        return round(sum(s.minutes for s in self.saisies) / 60, 2)

    @property
    def bloquee(self):
        return any(t.statut != "terminee" for t in self.bloquantes)

    @property
    def en_retard(self):
        return bool(self.echeance and self.echeance < date.today() and self.statut != "terminee")

    def vers_dict(self):
        return {
            "id": self.id,
            "titre": self.titre,
            "description": self.description,
            "statut": self.statut,
            "priorite": self.priorite,
            "echeance": self.echeance.isoformat() if self.echeance else None,
            "projet_id": self.projet_id,
            "assigne_id": self.assigne_id,
            "en_retard": self.en_retard,
            "sprint_id": self.sprint_id,
            "estimation_h": self.estimation_h,
            "temps_passe_h": self.temps_passe_h,
            "bloquee": self.bloquee,
        }


class MembreProjet(db.Model):
    """Accès partagé à un projet : propriétaire, éditeur ou lecteur."""
    __tablename__ = "membres_projet"
    __table_args__ = (db.UniqueConstraint("projet_id", "utilisateur_id"),)

    id = db.Column(db.Integer, primary_key=True)
    projet_id = db.Column(db.Integer, db.ForeignKey("projets.id"), nullable=False)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="editeur")
    ajoute_le = db.Column(db.DateTime, default=datetime.now)

    projet = db.relationship("Projet", backref=db.backref(
        "membres", cascade="all, delete-orphan"))
    utilisateur = db.relationship("Utilisateur", backref="participations")


class Etiquette(db.Model):
    __tablename__ = "etiquettes"
    __table_args__ = (db.UniqueConstraint("projet_id", "nom"),)

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(40), nullable=False)
    couleur = db.Column(db.String(7), default="#2563EB")
    projet_id = db.Column(db.Integer, db.ForeignKey("projets.id"), nullable=False)
    projet = db.relationship("Projet", backref=db.backref(
        "etiquettes", cascade="all, delete-orphan"))


taches_etiquettes = db.Table(
    "taches_etiquettes",
    db.Column("tache_id", db.Integer, db.ForeignKey("taches.id"), primary_key=True),
    db.Column("etiquette_id", db.Integer, db.ForeignKey("etiquettes.id"), primary_key=True),
)
Tache.etiquettes = db.relationship(
    "Etiquette", secondary=taches_etiquettes, backref="taches")


class SousTache(db.Model):
    __tablename__ = "sous_taches"

    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(160), nullable=False)
    faite = db.Column(db.Boolean, nullable=False, default=False)
    tache_id = db.Column(db.Integer, db.ForeignKey("taches.id"), nullable=False)
    cree_le = db.Column(db.DateTime, default=datetime.now)
    tache = db.relationship("Tache", backref=db.backref(
        "sous_taches", cascade="all, delete-orphan", order_by="SousTache.id"))


class Commentaire(db.Model):
    __tablename__ = "commentaires"

    id = db.Column(db.Integer, primary_key=True)
    texte = db.Column(db.Text, nullable=False)
    tache_id = db.Column(db.Integer, db.ForeignKey("taches.id"), nullable=False)
    auteur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=False)
    cree_le = db.Column(db.DateTime, default=datetime.now)
    tache = db.relationship("Tache", backref=db.backref(
        "commentaires", cascade="all, delete-orphan", order_by="Commentaire.cree_le"))
    auteur = db.relationship("Utilisateur")


class Activite(db.Model):
    """Journal d'audit : qui a fait quoi, et quand."""
    __tablename__ = "activites"

    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(60), nullable=False, index=True)
    detail = db.Column(db.String(255), default="")
    projet_id = db.Column(db.Integer, db.ForeignKey("projets.id"), nullable=True, index=True)
    acteur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=True)
    cree_le = db.Column(db.DateTime, default=datetime.now, index=True)
    projet = db.relationship("Projet", backref=db.backref(
        "activites", cascade="all, delete-orphan"))
    acteur = db.relationship("Utilisateur")


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, default="")
    lue = db.Column(db.Boolean, nullable=False, default=False, index=True)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=False)
    cree_le = db.Column(db.DateTime, default=datetime.now)
    utilisateur = db.relationship("Utilisateur", backref=db.backref(
        "notifications", cascade="all, delete-orphan", order_by="Notification.cree_le.desc()"))


class JetonApi(db.Model):
    """Jeton d'API personnel, stocké haché comme un mot de passe."""
    __tablename__ = "jetons_api"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(80), default="Jeton personnel")
    empreinte = db.Column(db.String(64), unique=True, index=True, nullable=False)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=False)
    cree_le = db.Column(db.DateTime, default=datetime.now)
    dernier_usage = db.Column(db.DateTime, nullable=True)
    utilisateur = db.relationship("Utilisateur", backref=db.backref(
        "jetons_api", cascade="all, delete-orphan"))


STATUTS_SPRINT = ("planifie", "actif", "termine")
LIBELLES_SPRINT = {"planifie": "Planifié", "actif": "En cours", "termine": "Terminé"}


class Sprint(db.Model):
    __tablename__ = "sprints"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(80), nullable=False)
    objectif = db.Column(db.String(255), default="")
    debut = db.Column(db.Date, nullable=False)
    fin = db.Column(db.Date, nullable=False)
    statut = db.Column(db.String(20), nullable=False, default="planifie")
    projet_id = db.Column(db.Integer, db.ForeignKey("projets.id"), nullable=False, index=True)
    projet = db.relationship("Projet", backref=db.backref(
        "sprints", cascade="all, delete-orphan", order_by="Sprint.debut"))
    taches = db.relationship("Tache", backref="sprint")

    @property
    def libelle_statut(self):
        return LIBELLES_SPRINT.get(self.statut, self.statut)

    @property
    def avancement(self):
        if not self.taches:
            return 0
        return round(100 * sum(t.statut == "terminee" for t in self.taches) / len(self.taches))


dependances = db.Table(
    "taches_dependances",
    db.Column("tache_id", db.Integer, db.ForeignKey("taches.id"), primary_key=True),
    db.Column("bloquante_id", db.Integer, db.ForeignKey("taches.id"), primary_key=True),
)
Tache.bloquantes = db.relationship(
    "Tache", secondary=dependances,
    primaryjoin=Tache.id == dependances.c.tache_id,
    secondaryjoin=Tache.id == dependances.c.bloquante_id,
    backref="bloque")


class PieceJointe(db.Model):
    """Fichier stocké en base : partagé entre les réplicas et inclus dans les sauvegardes."""
    __tablename__ = "pieces_jointes"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(160), nullable=False)
    taille = db.Column(db.Integer, nullable=False)
    contenu = db.deferred(db.Column(db.LargeBinary, nullable=False))
    tache_id = db.Column(db.Integer, db.ForeignKey("taches.id"), nullable=False, index=True)
    auteur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=False)
    cree_le = db.Column(db.DateTime, default=datetime.now)
    tache = db.relationship("Tache", backref=db.backref(
        "pieces_jointes", cascade="all, delete-orphan"))
    auteur = db.relationship("Utilisateur")


class SaisieTemps(db.Model):
    __tablename__ = "saisies_temps"

    id = db.Column(db.Integer, primary_key=True)
    minutes = db.Column(db.Integer, nullable=False)
    note = db.Column(db.String(160), default="")
    jour = db.Column(db.Date, nullable=False, default=date.today)
    tache_id = db.Column(db.Integer, db.ForeignKey("taches.id"), nullable=False, index=True)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=False)
    tache = db.relationship("Tache", backref=db.backref(
        "saisies", cascade="all, delete-orphan", order_by="SaisieTemps.jour"))
    utilisateur = db.relationship("Utilisateur")
