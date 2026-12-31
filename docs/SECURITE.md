# Sécurité

## Application
- Mots de passe hachés (Werkzeug, sel aléatoire), jetons API hachés
- Protection CSRF sur tous les formulaires
- Contrôle d'accès par rôle sur chaque projet et chaque tâche
- Requêtes paramétrées SQLAlchemy (anti-injection SQL)
- En-têtes de sécurité : CSP, X-Frame-Options, nosniff, Referrer-Policy
- Blocage après 5 échecs de connexion (Redis, repli en mémoire)
- Lien de réinitialisation signé, valable 1 heure, à usage unique
- Pièces jointes : extensions autorisées, 2 Mo, toujours téléchargées
- Export CSV protégé contre l'injection de formules
- Redirection `?next=` limitée aux chemins internes
- Secrets hors du dépôt (.env ignoré, secrets GitHub, Secret Kubernetes)

## Chaîne de livraison
- Versions épinglées, pip-audit et Bandit dans la CI
- Image scannée par Trivy (HIGH/CRITICAL bloquants), conteneur non-root
- Analyse CodeQL hebdomadaire, Dependabot (pip, Actions, Docker)
- Pipeline bloquant : aucun déploiement si un contrôle est rouge
- Alerte Prometheus après 5 échecs de connexion en 5 minutes
