# MatriX

Logiciel web de gestion commerciale, du stock, des approvisionnements et de la caisse pour une entreprise de matériaux de construction.

## Préparer l'environnement (Windows / PowerShell)

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py tailwind setup
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Ouvre `http://127.0.0.1:8000/`. SQLite est la base locale ; aucun serveur PostgreSQL n'est requis.

Au premier accès, le Responsable configure TOTP et enregistre ses dix codes de secours. Il peut ensuite créer les comptes métier depuis « Gérer les comptes ». Chaque compte créé doit changer son mot de passe lors de sa première connexion.

## Vérifications

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py verify_audit_chain
.\.venv\Scripts\ruff.exe check .
```

## Docker

Après copie de `.env.example` vers `.env`, lancer `docker compose up --build`. Les données SQLite persistent dans le volume `sqlite_data`.

Le projet est développé par phases conformément à `PROMPT_CODEX.md` et `cahier_des_charges.md`.

Les modules des phases 3 à 7 sont disponibles depuis l'accueil selon le profil : stock et inventaires, clients et ventes, validations Responsable, caisse et approvisionnement. Une facture soumise attend le Responsable; elle ne modifie le stock qu'après paiement, sauf vente à crédit autorisée sur un client d'appel d'offres. Les réceptions fournisseur et les écarts d'inventaire attendent également validation avant mise à jour du stock. Les paiements mixtes restent désactivés par défaut (`PAIEMENT_MIXTE_ACTIF=False`).

Les moyens Mobile Money et carte passent par `apps/caisse/gateways.py`, avec une passerelle simulée locale. Elle n'envoie aucune requête externe et ne stocke aucune donnée de carte; une passerelle réelle pourra remplacer cette classe.

## Données de démonstration et documentation

Après avoir créé au moins un compte Vente et un compte Responsable, tu peux charger les données fictives en développement avec :

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo
```

La commande ne crée ni ne modifie de compte. Elle peut être relancée sans dupliquer les données. Les parcours sont décrits dans [`docs/GUIDE_UTILISATEUR.md`](docs/GUIDE_UTILISATEUR.md), l'architecture dans [`docs/DOCUMENTATION_TECHNIQUE.md`](docs/DOCUMENTATION_TECHNIQUE.md), et le déploiement dans [`docs/GUIDE_DEPLOIEMENT.md`](docs/GUIDE_DEPLOIEMENT.md). Le rapport d'exécution et les limites de couverture sont dans [`docs/RAPPORT_DE_TESTS.md`](docs/RAPPORT_DE_TESTS.md); le tableau détaillé de conformité est dans [`docs/CONFORMITE.md`](docs/CONFORMITE.md).
