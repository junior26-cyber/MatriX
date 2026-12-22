# Atelier IT

Application web de gestion des ventes, stocks, approvisionnements et de la caisse d'une entreprise de matériaux de construction.

## Démarrage local

1. Créer un environnement Python 3.12 et installer `requirements.txt`.
2. Copier `.env.example` vers `.env` et remplacer `SECRET_KEY` par une valeur aléatoire.
3. Lancer `python manage.py migrate`, puis `make run`.
4. Ouvrir `http://127.0.0.1:8000/`. Le compte responsable se configure dans Django pendant la phase comptes.

Avec Docker : copier `.env.example` vers `.env`, puis exécuter `docker compose up --build`.

Le projet est construit par phases. La phase 1 met en place la configuration, la page de connexion et le cadre de déploiement ; les parcours métier arrivent ensuite.
