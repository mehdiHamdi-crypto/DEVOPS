# TaskFlow — Application de Gestion des Tâches avec Déploiement Automatisé

Projet DevOps réalisé par **Mehdi Hamdi** et **Amine Kerroumi**
(Université Privée de Fès — UPF, encadré par le Pr Youssef AOUNZOU).

TaskFlow permet de gérer des projets et des tâches (statuts, priorités,
échéances, assignation) et met en œuvre une chaîne complète de
**déploiement automatisé** : à chaque push sur `main`, GitHub Actions
teste le code, construit et scanne l'image Docker, la publie sur
GitHub Container Registry (GHCR), puis déploie automatiquement.

## Répartition des tâches

| Partie | Membre | Contenu |
|---|---|---|
| 1 · Application | Mehdi Hamdi | Flask, base de données, règles métier, pages, API, sécurité des accès |
| 2 · Déploiement automatisé | Amine Kerroumi | Docker, Docker Compose, Git, pipeline CI/CD GitHub Actions, GHCR, Kubernetes, monitoring |

## Fonctionnalités

- **Comptes** : inscription, connexion, profil, mot de passe oublié par e-mail,
  blocage après 5 échecs, administration des utilisateurs
- **Projets en équipe** : rôles propriétaire / éditeur / lecteur, étiquettes,
  archivage, suppression confirmée
- **Tâches** : fiche détaillée, priorité, échéance, assignation, sous-tâches,
  commentaires, pièces jointes, dépendances, estimation et temps passé
- **Vues** : Kanban avec glisser-déposer, liste filtrable, calendrier, recherche
- **Sprints** : planification et graphique burndown
- **Pilotage** : tableau de bord, activité hebdomadaire, export CSV, journal d'audit
- **API REST v1** avec jetons personnels révocables
- **Interface** responsive avec mode clair et sombre, sans bibliothèque externe
- **Supervision** : `/health`, métriques Prometheus, alertes, Grafana

## Lancer le projet

### Avec Docker Compose (recommandé)

```bash
cp .env.example .env   # puis changer les valeurs
docker compose up -d --build
```

| Service | Adresse | Rôle |
|---|---|---|
| Application | http://localhost:5000 | Flask + Gunicorn |
| PostgreSQL | interne | Base de données (port non publié) |
| Prometheus | http://localhost:9090 | Collecte des métriques |
| Alertmanager | http://localhost:9093 | Alertes par e-mail |
| Grafana | http://localhost:3000 | Tableaux de bord provisionnés |
| Mailpit | http://localhost:8025 | E-mails de démonstration |
| Worker, Redis | internes | Rappels d'échéance, compteur des échecs de connexion |

Comptes de démonstration : `mehdi@taskflow.local` / `Mehdi123!`
et `amine@taskflow.local` / `Amine123!`.

### En local sans Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest --cov=app
flake8 app tests run.py gunicorn.conf.py
```

## Base de données

Le schéma est géré par Alembic (`migrations/`) et mis à jour au démarrage.
Une base créée par la version 1.0 est migrée sans perte. Après une modification
des modèles : `SANS_INITIALISATION=1 flask --app run db migrate -m "message"`.

Premier administrateur hors démonstration :
`flask --app run creer-admin vous@exemple.ma`.

## Déploiement automatisé (CI/CD)

Le pipeline `.github/workflows/ci-cd.yml` se lance à chaque push et
chaque pull request vers `main` :

1. **Lint** — flake8
2. **Tests unitaires** — pytest avec couverture
3. **Tests d'intégration** — démarrage réel sur PostgreSQL 16
4. **Audit des dépendances** — pip-audit
5. **Image Docker** — construction, test de fumée sur `/health` et
   `/metrics`, scan de vulnérabilités Trivy (HIGH/CRITICAL bloquants)
6. **Publication** — image poussée sur GHCR avec les tags `latest`
   et le SHA du commit (push sur `main` uniquement)
7. **Déploiement** — si les secrets `DEPLOY_HOST`, `DEPLOY_USER` et
   `DEPLOY_SSH_KEY` sont définis, le pipeline se connecte en SSH au
   serveur et lance `scripts/deploy.sh` ; sinon le déploiement est
   simulé et les manifestes Kubernetes sont validés par kubeconform.

`scripts/deploy.sh` tire la nouvelle image, redémarre les conteneurs
avec Docker Compose, vérifie `/health` et lance automatiquement
`scripts/rollback.sh` (retour à l'image précédente) en cas d'échec.

### Secrets GitHub à définir pour le déploiement réel

| Secret | Rôle |
|---|---|
| `DEPLOY_HOST` | Adresse du serveur |
| `DEPLOY_USER` | Utilisateur SSH |
| `DEPLOY_SSH_KEY` | Clé privée SSH de déploiement |

Le serveur doit contenir le projet dans `/opt/taskflow` avec un
fichier `.env` de production.

## Kubernetes

```bash
kubectl apply -f k8s/
kubectl get pods -n taskflow
```

Namespace, ConfigMap et Secret, PostgreSQL avec volume persistant,
application en 2 réplicas avec RollingUpdate sans coupure, sondes
readiness/liveness et Service NodePort 30500. Les manifestes sont
validés par kubeconform dans la CI.

## Structure du projet

```
app/                  Application Flask (modèles, services, vues/, API v1, worker)
migrations/           Schéma de base versionné (Alembic)
tests/                Tests pytest (règles métier et routes)
monitoring/           Configuration Prometheus
k8s/                  Manifestes Kubernetes (00 à 07)
helm/                 Chart Helm
docs/                 Planning 8 semaines, architecture, API, déploiement, sécurité
scripts/              deploy.sh et rollback.sh
.github/workflows/    Pipeline CI/CD GitHub Actions
Dockerfile            Image de l'application
docker-compose.yml    Pile complète en une commande
```

## Sécurité

Versions épinglées, dépendances auditées, image scannée par Trivy,
conteneur non-root, secrets hors du dépôt, pipeline bloquant,
mots de passe hachés, CSRF, requêtes paramétrées et contrôle
d'accès par propriétaire sur chaque projet et chaque tâche.
