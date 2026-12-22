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

## Architecture métier

| Application | Responsabilité |
|---|---|
| `comptes` | utilisateur personnalisé, authentification, changement initial du mot de passe, TOTP et gestion des comptes |
| `core` | accueil par rôle, tableaux de bord, rapports, export CSV, permissions communes |
| `stock` | catégories, produits, mouvements append-only par service et inventaires |
| `clients` | fiches client, particuliers et appels d'offres |
| `ventes` | devis, pro forma, factures, lignes à prix figé, séquences de numéros |
| `validations` | demandes et décisions du Responsable |
| `caisse` | paiements idempotents, dépenses, reçus imprimables et arrêt journalier |
| `approvisionnement` | fournisseurs, commandes, réceptions et écarts |
| `journal` | événements d'audit liés par SHA-256 |

Flux principaux : une facture passe de `BROUILLON` à `EN_ATTENTE_VALIDATION`, puis `VALIDEE` ou `REJETEE`; le paiement complet entraîne `PAYEE` et une sortie de stock. Une facture d'appel d'offres autorisée par le Responsable passe à `A_CREDIT`, puis à `SOLDEE` après paiements. Une commande fournisseur attend le Responsable avant réception. Les quantités reçues restent sans effet stock jusqu'à la validation de la réception. Un inventaire suit `EN_COURS` → `ECARTS_IDENTIFIES` → `VALIDE`.

`DemandeValidation` référence un objet par son type et son identifiant. Le service vérifie le statut courant et interdit au demandeur de décider sa propre demande. Les transitions exécutées (mouvement de stock, réception, paiement ou annulation) sont transactionnelles et journalisées.

## Rapports et périmètre

Les rapports ventes, stock et caisse sont filtrés en base par période. Les rapports du profil Vente sont filtrés par `createur=request.user`; le Responsable voit les données globales. L'export CSV neutralise les valeurs de cellule qui pourraient être interprétées comme une formule de tableur. Les principales listes sont paginées côté serveur et les relations affichées utilisent `select_related` ou `prefetch_related`.

## Paiement simulé

`apps/caisse/gateways.py` expose le protocole `PasserellePaiement` et `PasserelleSimulee`. Aucun appel réseau n'est fait. Le service d'encaissement, les mouvements de caisse, le reçu, la transition de statut et la sortie stock ne dépendent pas d'un fournisseur réel. La simulation accepte actuellement tout montant valide; elle ne propose pas encore d'écran pour forcer un refus. Le reçu est une page HTML imprimable, pas un PDF généré côté serveur.

## Vérifications et limites connues

Les tests actuels couvrent 11 parcours de recette, 13 scénarios de sécurité et 13 tests graphiques/recherche/tableaux de bord. Le rapport `docs/RAPPORT_DE_TESTS.md` donne les résultats et la couverture par service. La concurrence de stock doit être exercée avec PostgreSQL avant une mise en production multi-processus. Le verrou de caisse est appliqué par service; aucune contrainte SQL multi-moteur ne bloque les écritures ORM directes après arrêt. La génération PDF côté serveur, les tests complets de chaque règle RG et la couverture de 85 % restent des travaux à terminer.




## Présentation et graphiques

`static/css/tokens.css` centralise couleurs, typographie, espacements et rayons. Le thème respecte la préférence système et peut être basculé puis mémorisé. Les scripts sont auto-hébergés sous la CSP `script-src 'self'`; aucun CDN ou script inline n'est ajouté.

Les API `/rapports/api/<type>/` et `/tableau-de-bord/api/graphiques/` exigent une session, valident les périodes, limitent les appels à 30 par minute et mettent en cache les agrégats 45 secondes par utilisateur/période. Les résultats Vente sont filtrés par créateur. Chart.js 4.6.3 est auto-hébergé dans `static/vendor/chart.umd.min.js`; la configuration commune et la palette cyan/turquoise/bleu sont dans `static/js/charts/config.js` et `static/css/tokens.css`.

Les graphiques et reçus sont imprimables depuis le navigateur; WeasyPrint n'est pas installé, donc le PDF serveur reste à faire. Les listes utilisent pagination serveur et tri/filtre local sur la page affichée.
