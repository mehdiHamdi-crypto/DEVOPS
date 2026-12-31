# Architecture de TaskFlow

## Vue d'ensemble

```
Navigateur ──► Flask/Gunicorn (:5000) ──► PostgreSQL 16 (interne)
                    │  /health /metrics
                    ▼
              Prometheus (:9090) ──► Alertmanager (:9093) ──► e-mail (Mailpit)
                    │
                    ▼
                Grafana (:3000, tableau provisionné)

Worker (rappels) ──► PostgreSQL + SMTP Mailpit (:8025)
Redis (:6379 interne) : compteur des échecs de connexion
```

## Couches de l'application

| Couche | Fichiers | Rôle |
|---|---|---|
| Modèles | `app/models.py` | Utilisateurs, projets, tâches, sprints, membres, étiquettes, sous-tâches, commentaires, pièces jointes, temps, dépendances, activités, notifications, jetons |
| Services | `app/services.py` | Règles métier testables sans HTTP |
| Vues | `app/vues/` (un fichier par domaine) | Pages, API JSON, API REST v1 |
| Métriques | `app/metrics.py` | Compteurs, histogrammes et jauges Prometheus |
| Worker | `app/worker.py` | Rappels d'échéance, notifications, e-mails |
| Interface | `app/templates/`, `app/static/` | Jinja2, CSS et JavaScript sans framework, police IBM Plex hébergée localement |
| Migrations | `migrations/` | Versions du schéma (Alembic) |

## Décisions techniques

- **Un seul processus Gunicorn, plusieurs threads** : les compteurs
  Prometheus restent cohérents en mémoire.
- **Règles métier hors des routes** : tests unitaires rapides et fins.
- **Accès par rôle** : propriétaire, éditeur, lecteur ; le lecteur ne
  peut ni créer ni modifier, vérifié côté serveur sur chaque route.
- **Jetons API hachés** (SHA-256) : un jeton volé dans la base est inutilisable.
- **Journal d'activité** : chaque création, changement de statut,
  commentaire et invitation est tracé avec son auteur.
- **Migrations au démarrage sous verrou PostgreSQL** : deux réplicas ne
  migrent jamais en même temps.
- **Pièces jointes en base** (2 Mo maximum) : partagées entre réplicas sans
  volume commun.
- **Graphiques SVG générés côté serveur** : aucune dépendance externe, CSP stricte.
