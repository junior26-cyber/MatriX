# Rapport de tests et de contrôles MatriX

## Exécution

Exécuté localement le 22 décembre 2026 avec Python 3.14, SQLite et Django 5.2.

| Contrôle | Résultat |
|---|---|
| `manage.py test` | **24 tests réussis** : 13 tests sécurité/comptes et 11 scénarios de recette |
| `manage.py check` | Réussi, aucun problème signalé |
| `manage.py check --deploy --settings=config.settings.prod` | Réussi, aucun problème signalé avec la configuration locale présente |
| `makemigrations --check --dry-run` | Aucune migration en attente |
| Ruff (code applicatif) | Réussi |
| Bandit `-ll` | Aucun signalement de sévérité moyenne ou élevée |
| `pip-audit -r requirements.txt` | Résultat transmis par l'utilisateur : aucune vulnérabilité connue; avertissement Windows de chemin temporaire sans incidence sur le résultat |
| Chargement des templates Django | Tous les templates chargés sans erreur |
| Chargement `seed_demo` répété | Nombres d'objets stables après stabilisation; aucun compte créé/modifié |

Les 11 scénarios de recette sont dans `apps/core/tests/test_recette.py` et suivent les cas de la section 11.2 du cahier : création produit, réception validée, soumission et validation de facture, vente payée, crédit appel d'offres, reçu, arrêt caisse, validation de commande, périmètre des ventes et rapport vendeur.

## Couverture mesurée

Commande :

```powershell
.\.venv\Scripts\python.exe -m coverage run manage.py test
.\.venv\Scripts\python.exe -m coverage report --include="apps/*/services.py,apps/*/selectors.py,apps/core/permissions.py"
```

Couverture agrégée sur les fichiers inclus : **63 %**, sous l'objectif de 85 % du prompt.

| Fichier | Couverture |
|---|---:|
| `apps/approvisionnement/services.py` | 83 % |
| `apps/caisse/services.py` | 79 % |
| `apps/core/permissions.py` | 80 % |
| `apps/journal/services.py` | 96 % |
| `apps/stock/selectors.py` | 50 % |
| `apps/stock/services.py` | 39 % |
| `apps/validations/services.py` | 53 % |
| `apps/ventes/selectors.py` | 100 % |
| `apps/ventes/services.py` | 56 % |

## Limites de la recette

Les 11 parcours nominaux passent, mais cela ne prouve pas toutes les variantes négatives des règles RG-01 à RG-12. Les tests de concurrence PostgreSQL, paiements mixtes, refus de passerelle, export CSV, erreurs de période, annulation avec remboursement, remise au-delà du seuil et refus d'inventaire restent à étendre. L'arrêt de caisse est bloqué au niveau service, pas par trigger SQL contre un accès ORM direct. Le reçu et les rapports sont imprimables depuis le navigateur, sans PDF généré côté serveur.

Le contrôle `pip-audit` a été réalisé par l'utilisateur dans son terminal et a répondu `No known vulnerabilities found`. Ici, une nouvelle interrogation de PyPI est bloquée par la politique réseau; le résultat local dépendra de la date de la prochaine exécution.
