# Hypothèses et points à confirmer

| Point | Choix retenu | Raison | Où modifier |
|---|---|---|---|
| Devise | FCFA (XOF), montants entiers | Cahier des charges et marché cible | Paramètres entreprise, phase 2 |
| Base locale | SQLite par défaut, PostgreSQL 16 avec Docker | Démarrage rapide prévu par le prompt ; PostgreSQL reste la cible | `.env` (`DATABASE_URL`) |
| Configuration de développement | `DEBUG=True` dans `config.settings.dev` | Itération locale ; production a son module dédié | `config/settings/dev.py` |
| Seuil de caisse de 200 000 | Aucun comportement activé avant clarification | Le cahier indique que la signification reste à préciser | Paramètre `seuil_caisse`, phase 2 |
| Paiements mixtes | Désactivés par défaut | À valider par l'entreprise | Paramètre `paiement_mixte_actif`, phase 2 |
| Historique conservé | Durée à définir ; ne pas purger par défaut | Le cahier laisse ce point à confirmer et l'audit doit rester traçable | Paramètre `duree_historique`, phase 2 |
| Équipements | Interface tablette d'abord, responsive | Compatibilité des équipements à confirmer | `static/css/app.css` |
| Réception de commande | Validation Responsable avant effet sur le stock | Hypothèse explicitement prescrite par le prompt | Service de réception, phase 7 |
| Runtime des assets | Ressources locales uniquement ; pas de CDN | CSP stricte exigée | `static/` et templates |
