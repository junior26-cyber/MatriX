# Conventions de travail MatriX

- Lire `PROMPT_CODEX.md` et `cahier_des_charges.md` avant toute modification m?tier.
- Application Django 5.2, Python 3.14, interface en fran?ais, SQLite en d?veloppement et PostgreSQL comme cible de production.
- Mod?les et champs en `snake_case` sans accents ; montants avec `Decimal`, jamais `float`.
- Placer les ?critures m?tier dans `services.py` et les lectures/filtrages par r?le dans `selectors.py`.
- Chaque vue d?clare explicitement les profils autoris?s ; acc?s refus? par d?faut.
- Modifier les statuts avec des services transactionnels d?di?s. Toute mutation de stock doit ?tre atomique et journalis?e.
- La commande `seed_demo` sert uniquement au d?veloppement. Elle ajoute des donn?es m?tier fictives (clients, produits, fournisseurs, commandes, etc.) et ne doit jamais cr?er, modifier ou r?initialiser des comptes utilisateurs.
- Ne pas ajouter les livraisons, retours, comptabilit? g?n?rale ou flotte de transport.
- Secrets dans l?environnement, ressources web auto-h?berg?es, aucune ressource externe au runtime.

## Commandes

- `make run` : serveur local.
- `make migrate` : migrations.
- `make assets` : compile Tailwind.
- `make lint` : Ruff.
- `make test` : tests Django.
- `docker compose up --build` : d?marrage local conteneuris? avec SQLite.
