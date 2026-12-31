from pathlib import Path
from datetime import datetime
import sqlite3

base = Path(__file__).resolve().parent
source = base / "instance" / "taskflow.db"
backup = source.with_name("taskflow-avant-enrichissement-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".db")
with sqlite3.connect(source) as original, sqlite3.connect(backup) as copie:
    original.backup(copie)

from app import create_app
from app.catalogue_demo import remplir_catalogue
from app.models import Projet, Tache, Sprint
app = create_app()
with app.app_context():
    ajout = remplir_catalogue()
    print(f"Tâches ajoutées : {ajout}")
    print(f"Projets : {Projet.query.count()} | Tâches : {Tache.query.count()} | Sprints : {Sprint.query.count()}")
print(f"Sauvegarde : {backup}")
