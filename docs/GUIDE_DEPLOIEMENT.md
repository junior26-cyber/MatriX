# Guide de déploiement MatriX

## Préparer la configuration

Le fichier `.env.example` sert de modèle. En production, définir au minimum un `SECRET_KEY` aléatoire privé, `DEBUG=False`, `ALLOWED_HOSTS` avec les vrais noms d'hôte et `CSRF_TRUSTED_ORIGINS` avec les origines HTTPS exactes. `config.settings.prod` refuse une clé secrète d'exemple et une liste d'hôtes vide. Ne jamais copier `.env` dans Git.

Le développement utilise SQLite. Pour une instance publique ou plusieurs processus applicatifs, configurer PostgreSQL et `DATABASE_URL` avec l'adaptateur de `requirements-postgres.txt` avant le déploiement; le verrouillage concurrent du stock doit être vérifié sur cette base.

## Déploiement Linux derrière HTTPS

Exemple de préparation dans un répertoire applicatif dédié :

```sh
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
# Ajouter requirements-postgres.txt pour PostgreSQL.
python manage.py migrate --settings=config.settings.prod
python manage.py collectstatic --noinput --settings=config.settings.prod
python manage.py check --deploy --settings=config.settings.prod
```

Lancer Gunicorn sous un compte système sans privilèges, derrière un reverse proxy qui termine TLS et transmet `X-Forwarded-Proto: https`. Le reverse proxy doit limiter la taille des requêtes et ne pas exposer directement le port Gunicorn. Le réglage Django `SECURE_PROXY_SSL_HEADER` suppose que l'en-tête transmis est fiable et écrasé par le proxy.

Exemple de commande de service (adapter le chemin et le nombre de workers) :

```sh
/srv/matrix/.venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3
```

Créer le premier compte technique avec `createsuperuser`, puis créer les comptes métiers dans MatriX. Ne pas lancer `seed_demo` en production. Configurer une vraie sauvegarde et vérifier les restaurations avant toute utilisation réelle.

## Sauvegarde et restauration SQLite (développement uniquement)

Arrêter le serveur avant de copier le fichier SQLite afin d'éviter une copie incohérente. Sous PowerShell :

```powershell
New-Item -ItemType Directory -Force backups
Copy-Item db.sqlite3 ("backups\matrix-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".sqlite3")
```

Pour restaurer, arrêter MatriX, copier la sauvegarde vérifiée vers `db.sqlite3`, puis redémarrer. Les fichiers de sauvegarde contiennent des données confidentielles et doivent être protégés et exclus du dépôt.

Pour PostgreSQL, utiliser `pg_dump -Fc` et `pg_restore`, chiffrer le stockage des sauvegardes et conserver une copie distincte du serveur. Documenter les durées de rétention avec l'entreprise avant d'activer une purge.

## Mise à jour

Sauvegarder la base, déployer la version, installer les dépendances, exécuter `manage.py migrate`, `collectstatic`, `check --deploy`, puis redémarrer le service. Garder la sauvegarde jusqu'à confirmation de bon fonctionnement. Ne jamais exécuter les tests contre la base de production.
