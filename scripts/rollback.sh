#!/usr/bin/env bash
# Retour à l'image précédente si le déploiement échoue.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .image-precedente ]; then
  echo "Aucune image précédente enregistrée."
  exit 1
fi
IMAGE="$(cat .image-precedente)"
echo "==> Retour arrière vers : $IMAGE"
TASKFLOW_IMAGE="$IMAGE" docker compose up -d --no-build
curl -fs http://127.0.0.1:5000/health
echo "Retour arrière terminé."
