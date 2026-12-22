# Hypothèses et points à confirmer

| Point | Choix provisoire | Raison | Configuration prévue |
|---|---|---|---|
| Devise | XOF, montants entiers | Cahier des charges | Paramètres entreprise |
| Base locale | SQLite | Demande de démarrage simplifié | `DATABASE_URL` |
| Base cible ultérieure | PostgreSQL 16 | Stack cible du prompt | Dépendance `psycopg` et `DATABASE_URL` |
| Seuil caisse 200 000 | Désactivé tant que non clarifié | Signification inconnue dans le cahier | Paramètre `seuil_caisse` |
| Paiements mixtes | Désactivés par défaut | À valider par l'entreprise | `paiement_mixte_actif` |
| Historique | Aucune purge automatique | Durée non confirmée et audit à préserver | `duree_historique` |
| Compatibilité matériel | Tablette d'abord, responsive | Équipements à confirmer | Styles de l'interface |
| Validation d'une réception | Responsable avant effet stock | Règle proposée par le prompt | Service de réception |
| Seuil de remise exceptionnelle | 0 désactive le seuil jusqu'à sa confirmation | Montant non précisé dans le cahier | `SEUIL_REMISE_EXCEPTIONNELLE` dans `.env` |
| Paiements mixtes | Désactivés par défaut | À activer explicitement après validation | `PAIEMENT_MIXTE_ACTIF` dans `.env` |
| Comptes de démonstration | Aucun compte n'est créé ou modifié par `seed_demo` | Décision explicite de l'utilisateur | Utilise des comptes Vente et Responsable déjà présents |
| Export PDF des rapports | Impression navigateur, SVG conservé dans la page imprimée | WeasyPrint absent et accès réseau bloqué | Bouton Imprimer / PDF; génération serveur après installation/validation de WeasyPrint |
