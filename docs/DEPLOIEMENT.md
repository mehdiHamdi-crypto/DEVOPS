# Déploiement automatisé

## Chaîne complète

```
push sur main
  └─► CI : lint · tests · intégration PostgreSQL · audit + Bandit
        └─► Image Docker : build · test de fumée · scan Trivy
              └─► Publication GHCR (tags latest + SHA du commit)
                    └─► Déploiement SSH : scripts/deploy.sh
                          ├─► docker compose up -d (nouvelle image)
                          ├─► contrôle /health (30 essais)
                          └─► échec → scripts/rollback.sh automatique
```

## Préparer le serveur

1. Installer Docker et Docker Compose sur le serveur.
2. Cloner le dépôt dans `/opt/taskflow`, créer `.env` de production.
3. Créer une clé SSH de déploiement et l'autoriser sur le serveur.
4. Définir les secrets GitHub : `DEPLOY_HOST`, `DEPLOY_USER`,
   `DEPLOY_SSH_KEY`.

Sans ces secrets, le pipeline simule le déploiement et valide les
manifestes Kubernetes : la chaîne reste démontrable sans serveur.

## Kubernetes et Helm

```bash
kubectl apply -f k8s/                 # namespace → networkpolicy
helm install taskflow ./helm/taskflow # ou le chart Helm
kubectl get pods,hpa -n taskflow
```

2 réplicas minimum, HPA jusqu'à 6 (CPU 70 %), RollingUpdate sans
coupure, PodDisruptionBudget, Ingress HTTPS, NetworkPolicy qui
n'autorise que l'application à joindre PostgreSQL.
