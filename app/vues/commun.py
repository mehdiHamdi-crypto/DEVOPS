"""Contrôle d'accès partagé par toutes les vues."""
from urllib.parse import urlsplit

from flask import abort, redirect, request
from flask_login import current_user

from ..models import Projet, Tache, db
from ..services import role_dans_projet


def projet_ou_404(projet_id, ecriture=False, proprietaire=False):
    projet = db.session.get(Projet, projet_id)
    if projet is None:
        abort(404)
    role = role_dans_projet(current_user, projet)
    if role is None or (ecriture and role == "lecteur"):
        abort(403)
    if proprietaire and role != "proprietaire":
        abort(403)
    return projet


def tache_ou_404(tache_id, ecriture=False):
    tache = db.session.get(Tache, tache_id)
    if tache is None:
        abort(404)
    role = role_dans_projet(current_user, tache.projet)
    if role is None or (ecriture and role == "lecteur"):
        abort(403)
    return tache


def retour(defaut):
    """Revient à la page d'origine, uniquement si elle appartient à l'application."""
    origine = urlsplit(request.referrer or "")
    if origine.netloc == request.host and origine.path.startswith("/"):
        return redirect(origine.path + (f"?{origine.query}" if origine.query else ""))
    return redirect(defaut)


def chemin_local(cible):
    """Valide le paramètre ?next= pour éviter les redirections ouvertes."""
    if cible and cible.startswith("/") and not cible.startswith(("//", "/\\")):
        if "\\" not in cible and not urlsplit(cible).netloc:
            return cible
    return None
