"""Pages et API, découpées par domaine."""
from .admin import bp as admin
from .api import bp as api
from .auth import bp as auth
from .compte import bp as compte
from .projets import bp as projets
from .sprints import bp as sprints
from .tableau import bp as tableau
from .taches import bp as taches

BLUEPRINTS = (auth, tableau, projets, taches, sprints, compte, admin, api)
