# Atelier IT — conventions de travail

- Lire `PROMPT_CODEX.md` et `cahier_des_charges.md` avant tout travail métier.
- Application Django 5.2, Python 3.14, interface en français et SQLite en développement.
- Modèles et champs en `snake_case` sans accents ; montants avec `Decimal`, jamais `float`.
- Logique d’écriture dans `services.py`, lectures et filtrage par rôle dans `selectors.py`.
- Chaque vue déclare explicitement ses profils autorisés ; accès refusé par défaut.
- Les statuts ne changent que par des services transactionnels dédiés.
- Toute mutation de stock doit être atomique et journalisée.
- Ne pas ajouter les livraisons, retours, comptabilité générale ou flotte de transport.
- Secrets dans l’environnement, ressources web auto-hébergées, aucune ressource externe au runtime.

## Commandes

- `make run` : serveur local.
- `make migrate` : migrations.
- `make assets` : compile Tailwind.
- `make lint` : Ruff.
- `make test` : tests Django.
- `docker compose up --build` : démarrage local conteneurisé avec SQLite.
