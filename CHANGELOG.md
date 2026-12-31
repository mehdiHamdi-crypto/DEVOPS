# Journal des versions

## 2.0.0
- Nouvelle interface (barre latérale, mode sombre, mobile)
- Sprints et burndown, fiche tâche, pièces jointes, temps, dépendances
- Kanban glisser-déposer, vue liste, filtres
- Profil, mot de passe oublié, administration, limitation des tentatives
- Migrations Alembic ; worker et Redis ajoutés à Kubernetes
- Corrections : panneaux équipe et étiquettes invisibles ; changement de
  statut et confirmation de suppression bloqués par la CSP ; API par jeton
  refusée par la protection CSRF sur POST, PATCH et DELETE ; tous les comptes
  proposés à l'assignation ; SQLAlchemy non épinglé, démarrage impossible sur
  PostgreSQL avec la version 2.1

## 1.0.0 — Soutenance
- Application complète : projets, tâches, équipes et rôles, étiquettes,
  commentaires, sous-tâches, calendrier, notifications, rapports CSV
- API REST v1 avec jetons personnels et pagination
- Worker de rappels d'échéance avec e-mails
- Docker Compose : 8 services (app, worker, PostgreSQL, Redis, Mailpit,
  Prometheus, Alertmanager, Grafana)
- CI/CD GitHub Actions en 7 étapes, publication GHCR, déploiement SSH
  avec rollback automatique, CodeQL et Dependabot
- Kubernetes : HPA, Ingress, NetworkPolicy, PodDisruptionBudget, Helm

## 0.3.0 — Supervision
- Métriques Prometheus, six règles d'alerte, Grafana provisionné

## 0.2.0 — Conteneurisation
- Dockerfile, Docker Compose, healthchecks

## 0.1.0 — Socle
- Authentification, projets, tâches, tableau de bord
