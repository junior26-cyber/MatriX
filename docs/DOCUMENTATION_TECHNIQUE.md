# Documentation technique — MatriX

## Comptes et permissions

Le modèle `comptes.Utilisateur` remplace le modèle utilisateur Django. Son champ `profil` prend l'une des valeurs `VENTE`, `STOCK`, `CAISSE` ou `RESPONSABLE`. Le booléen `est_admin_technique` permet à une personne désignée de gérer les comptes. Le changement initial de mot de passe est piloté par `doit_changer_mdp`.

Les vues métier déclarent les profils acceptés avec `profils_requis(...)`, ou passent par `admin_technique_requis`. Une vue sans permission déclarée n'est pas considérée comme une vue métier autorisée. Les refus authentifiés sont ajoutés au journal d'audit.

## Connexion et second facteur

Les mots de passe utilisent Argon2 et les validateurs Django (12 caractères minimum, mot de passe courant refusé, contrôle de similarité et valeurs numériques seules refusées). Django renouvelle la session lors de l'authentification ; les sessions expirent après 30 minutes d'inactivité. Les cookies sont `HttpOnly` et `SameSite=Lax`, et `Secure` en production.

Axes bloque après cinq échecs pendant quinze minutes, en combinant identifiant et IP. Une limitation de débit complète le contrôle de la connexion et des écritures sensibles. Les comptes Responsable et administrateur technique doivent configurer un appareil TOTP. Dix codes de secours à usage unique sont présentés une seule fois après l'enrôlement.

## Journal d'audit

`journal.JournalAudit` est append-only au niveau du modèle : une mise à jour ou suppression via `save()` / `delete()` échoue. `journal.services.enregistrer_evenement()` ajoute les événements dans une transaction et calcule une empreinte SHA-256 chaînée à l'entrée précédente. Les connexions, échecs, verrouillages, actions de compte, changements de mot de passe, 2FA et refus d'accès sont tracés.

Vérifier l'intégrité :

```powershell
.\.venv\Scripts\python.exe manage.py verify_audit_chain
```

Les logs de sécurité complémentaires sont en JSON dans `logs/application.jsonl`, avec rotation à 5 Mo et cinq sauvegardes.

## Base de données

SQLite est configurée pour le développement. Les migrations sont versionnées sous chaque application Django. PostgreSQL sera ajouté ultérieurement par la dépendance séparée et la configuration `DATABASE_URL`.
