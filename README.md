# Atelier IT

Logiciel web de gestion commerciale, stock, approvisionnement et caisse pour une entreprise de matériaux de construction.

## Préparer l'environnement (Windows / PowerShell)

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Ouvrir `http://127.0.0.1:8000/`. La base SQLite `db.sqlite3` est créée localement. Aucun service PostgreSQL n'est requis pour cette phase.

## Docker

Après avoir copié `.env.example` en `.env`, lancer `docker compose up --build`. SQLite est conservée dans le volume `sqlite_data`.

Le produit est développé par phases. La première phase pose la configuration, la connexion et le socle visuel.
