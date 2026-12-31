#!/usr/bin/env bash
# Déploiement automatisé de TaskFlow sur le serveur.
# Usage : IMAGE=ghcr.io/<propriétaire>/taskflow:<sha> ./scripts/deploy.sh
set -euo pipefail

IMAGE="${IMAGE:-taskflow:latest}"
cd "$(dirname "$0")/.."

echo "==> Image déployée : $IMAGE"
echo "$IMAGE" > .image-precedente.tmp
[ -f .image-actuelle ] && cp .image-actuelle .image-precedente || true

docker pull "$IMAGE" || echo "Image locale utilisée (pas de registre)."
TASKFLOW_IMAGE="$IMAGE" docker compose up -d --no-build

echo "==> Vérification de santé"
for i in $(seq 1 30); do
  if curl -fs http://127.0.0.1:5000/health > /dev/null; then
    echo "Application en ligne."
    mv .image-precedente.tmp .image-actuelle
    docker image prune -f > /dev/null || true
    exit 0
  fi
  sleep 2
done

echo "Échec du contrôle de santé : retour arrière."
./scripts/rollback.sh
exit 1
