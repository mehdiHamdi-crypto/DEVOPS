# Contribuer à TaskFlow

1. `git pull` avant de commencer, petits commits aux messages explicites
   (`feat:`, `fix:`, `docs:`, `ci:`...).
2. Installer les hooks : `pre-commit install`.
3. Avant de pousser : `make lint && make test`.
4. Ouvrir une pull request vers `main` ; le pipeline doit être vert
   et la relecture croisée faite avant fusion.
5. Aucun secret dans le dépôt : `.env` reste local.
