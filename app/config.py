import os


def _bool(name, default="false"):
    return os.getenv(name, default).lower() in ("1", "true", "yes", "oui")


class Config:
    NOM_APP = "TaskFlow"
    SECRET_KEY = os.getenv("SECRET_KEY", "cle-de-developpement-a-changer")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///taskflow.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
    DONNEES_DEMO = _bool("DONNEES_DEMO", "true")
    REDIS_URL = os.getenv("REDIS_URL", "")
    URL_APPLICATION = os.getenv("URL_APPLICATION", "http://localhost:5000")
    MAX_CONTENT_LENGTH = 3 * 1024 * 1024
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # À activer derrière HTTPS uniquement.
    SESSION_COOKIE_SECURE = _bool("COOKIES_SECURISES")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    WTF_CSRF_ENABLED = False
    DONNEES_DEMO = False
    REDIS_URL = ""
