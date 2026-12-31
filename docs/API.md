# API REST v1

## Authentification

Créer un jeton personnel (connecté) :

```bash
curl -X POST http://localhost:5000/api/v1/jetons \
  -H "Cookie: session=..." -d "nom=Mon script"
# {"jeton": "tf_...", "message": "Conservez ce jeton..."}
```

Puis l'utiliser en en-tête `Authorization: Bearer tf_...`.
Le jeton n'est affiché qu'une fois et stocké haché en base.

## Endpoints

| Méthode | URL | Description |
|---|---|---|
| GET | `/api/v1/projets` | Projets accessibles et rôle |
| GET | `/api/v1/taches?statut=en_cours&page=1&per_page=20` | Liste paginée |
| POST | `/api/v1/taches` | Créer (`projet_id`, `titre`, `priorite`) |
| GET | `/api/v1/taches/<id>` | Détail |
| PATCH | `/api/v1/taches/<id>` | Modifier titre, priorité, statut |
| DELETE | `/api/v1/taches/<id>` | Supprimer (204) |
| GET | `/api/taches`, `/api/statistiques` | API de session (pages) |
| GET | `/health`, `/metrics` | Santé et métriques Prometheus |

## Exemple

```bash
curl http://localhost:5000/api/v1/taches \
  -H "Authorization: Bearer tf_..."
curl -X POST http://localhost:5000/api/v1/taches \
  -H "Authorization: Bearer tf_..." -H "Content-Type: application/json" \
  -d '{"projet_id": 1, "titre": "Relire le rapport", "priorite": "haute"}'
```

Codes : 401 jeton invalide, 403 accès refusé ou lecture seule,
404 tâche introuvable, 400 données invalides.
