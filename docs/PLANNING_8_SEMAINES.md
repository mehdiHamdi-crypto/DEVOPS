# Planning de réalisation — 8 semaines

Projet de **Mehdi Hamdi** (application) et **Amine Kerroumi** (Docker, CI/CD,
déploiement), avec relecture croisée chaque semaine.

| Semaine | Thème | Mehdi (application) | Amine (déploiement) | Livrable |
|---|---|---|---|---|
| 1 | Cadrage | Analyse du besoin, modèle de données, maquettes | Dépôt Git, conventions, choix de la chaîne CI/CD | Dossier de conception |
| 2 | Socle | Authentification, projets, tâches, premiers tests | Dockerfile, Docker Compose avec PostgreSQL | Application minimale conteneurisée |
| 3 | Collaboration | Équipes et rôles, étiquettes, commentaires, sous-tâches | Pipeline GitHub Actions : lint, tests, intégration | Pipeline vert sur `main` |
| 4 | Pilotage | Sprints, burndown, estimation et suivi du temps | Publication GHCR, scan Trivy, pip-audit, Bandit | Image publiée et scannée |
| 5 | Ergonomie | Refonte de l'interface, Kanban glisser-déposer, mode sombre | Métriques Prometheus, alertes, Grafana | Supervision en place |
| 6 | Intégrations | API REST, notifications, worker, pièces jointes, dépendances | Déploiement SSH et retour arrière automatique | Déploiement automatisé |
| 7 | Sécurité et données | Limitation des tentatives, réinitialisation du mot de passe, administration, migrations Alembic | Kubernetes, Helm, Redis, CodeQL, Dependabot | Version 2.0 candidate |
| 8 | Finalisation | Tests, corrections, documentation | Test de mise à jour, répétition du déploiement | Rapport et soutenance |
