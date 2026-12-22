# Conventions de contribution — Atelier IT

- Lire `cahier_des_charges.md` et `PROMPT_CODEX.md` avant toute modification métier.
- Python 3.12+, Django 5.2, interface en français ; modèles et champs en `snake_case` sans accents.
- La logique métier d'écriture appartient à `services.py`, les lectures filtrées à `selectors.py` ; vues minces.
- Toute vue doit déclarer explicitement ses profils autorisés. Refus par défaut et filtrage des objets dans les querysets.
- Toute transition d'état passe par un service transactionnel ; ne jamais modifier directement un statut métier.
- Argent en `Decimal`, jamais en `float`. Mutations de stock atomiques avec verrouillage.
- Conserver les frontières de rôles, l'audit et les règles RG-01 à RG-12. Ne pas ajouter livraisons, retours, comptabilité générale ni flotte.
- Les secrets restent dans l'environnement ; aucune ressource front externe au runtime.

## Commandes

- `make run` : serveur local.
- `make migrate` : migrations.
- `make assets` : compile le CSS Tailwind local.
- `make lint` : Ruff (à installer dans l'environnement de développement).
- `make test` : tests Django.
- `docker compose up --build` : environnement Docker avec PostgreSQL.
