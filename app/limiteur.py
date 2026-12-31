"""Protection contre la force brute : 5 échecs de connexion par tranche de 5 minutes.

Les compteurs sont stockés dans Redis (partagés entre les réplicas) ;
sans REDIS_URL, ou si Redis est indisponible, ils restent en mémoire.
"""
import logging
import time

from flask import current_app

logger = logging.getLogger("taskflow.limiteur")
MAX_ECHECS = 5
FENETRE = 300
_memoire = {}


def _redis():
    url = current_app.config.get("REDIS_URL")
    if not url:
        return None
    import redis
    return redis.Redis.from_url(url, socket_timeout=1, socket_connect_timeout=1)


def _memoire_valide(cle):
    nombre, expiration = _memoire.get(cle, (0, 0))
    return (nombre, expiration) if expiration > time.time() else (0, time.time() + FENETRE)


def est_bloque(cle):
    try:
        client = _redis()
        if client:
            return int(client.get(f"echecs:{cle}") or 0) >= MAX_ECHECS
    except Exception:
        logger.warning("Redis indisponible : compteur en mémoire")
    return _memoire_valide(cle)[0] >= MAX_ECHECS


def noter_echec(cle):
    try:
        client = _redis()
        if client:
            if client.incr(f"echecs:{cle}") == 1:
                client.expire(f"echecs:{cle}", FENETRE)
            return
    except Exception:
        logger.warning("Redis indisponible : compteur en mémoire")
    nombre, expiration = _memoire_valide(cle)
    _memoire[cle] = (nombre + 1, expiration)


def reinitialiser(cle=None):
    if cle is None:
        _memoire.clear()
        return
    _memoire.pop(cle, None)
    try:
        client = _redis()
        if client:
            client.delete(f"echecs:{cle}")
    except Exception:
        logger.warning("Redis indisponible")
