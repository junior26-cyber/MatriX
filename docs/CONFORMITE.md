# Conformité aux fonctions FS et règles RG

L'état « partielle » indique soit une limite fonctionnelle décrite, soit une couverture de test incomplète. « Implémentée, test manquant » signifie que le parcours existe mais n'est pas couvert par un test dédié.

## Fonctions de service

| ID | État | Fichiers principaux | Test actuel |
|---|---|---|---|
| FS-01 Enregistrer les ventes et produits | Implémentée | `apps/ventes/services.py`, `apps/ventes/views.py` | `test_03`, `test_05` |
| FS-02 Consulter le stock avant vente | Partielle : catalogue visible et stock revérifié à la soumission/paiement | `apps/stock/selectors.py`, `apps/ventes/services.py` | `test_05`, pas de test d'insuffisance |
| FS-03 Devis, pro forma et factures | Implémentée | `apps/ventes/models.py`, `apps/ventes/services.py` | Test dédié manquant |
| FS-04 Remises en pourcentage ou montant | Implémentée, seuil optionnel | `apps/ventes/services.py`, `SEUIL_REMISE_EXCEPTIONNELLE` | Test dédié manquant |
| FS-05 Soumettre facture au Responsable | Implémentée | `apps/ventes/services.py`, `apps/validations/services.py` | `test_03`, `test_04` |
| FS-06 Crédit appel d'offres et restant dû | Implémentée | `apps/validations/services.py`, `apps/caisse/services.py` | `test_06`; paiement partiel non testé |
| FS-07 Vendeur limité à ses ventes | Implémentée | `apps/ventes/selectors.py`, `apps/ventes/views.py` | `test_10`, `test_11` |
| FS-08 Produits, catégories, unités et prix | Implémentée | `apps/stock/models.py`, `apps/stock/services.py` | `test_01` |
| FS-09 Entrées/sorties de stock | Implémentée par services validés | `apps/stock/services.py`, `apps/caisse/services.py` | `test_02`, `test_05` |
| FS-10 Stock modifié après validation | Implémentée | `apps/validations/services.py`, `apps/caisse/services.py` | `test_02`, `test_05` |
| FS-11 État et historique du stock | Implémentée | `apps/stock/selectors.py`, rapports core | Test dédié manquant |
| FS-12 Inventaires et écarts | Implémentée | `apps/stock/services.py`, `apps/validations/services.py` | Test dédié manquant |
| FS-13 Fournisseurs | Implémentée | `apps/approvisionnement/models.py`, `services.py` | Création utilisée dans `test_02`, `test_09` |
| FS-14 Préparer commandes | Implémentée | `apps/approvisionnement/services.py` | `test_09` |
| FS-15 Soumettre commandes | Implémentée | `apps/approvisionnement/services.py`, validations | `test_09` |
| FS-16 Réceptions et écarts | Implémentée, réception partielle | `apps/approvisionnement/services.py` | `test_02` (réception complète) |
| FS-17 Paiements espèces, mobile, carte simulée | Implémentée | `apps/caisse/gateways.py`, `services.py` | `test_05`, `test_07` |
| FS-18 Paiements mixtes configurables | Implémentée, désactivée par défaut | `config/settings/base.py`, `apps/caisse/services.py` | Test dédié manquant |
| FS-19 Recettes et dépenses | Implémentée | `apps/caisse/services.py` | Test dépense manquant |
| FS-20 Reçu de paiement | Reçu imprimable HTML; PDF serveur absent | `apps/caisse/views.py`, `templates/caisse/recu.html` | `test_07` vérifie numéro et lien |
| FS-21 Arrêt de caisse quotidien | Implémentée au niveau service | `apps/caisse/services.py`, modèles | `test_08` |
| FS-22 Gérer les comptes | Implémentée | `apps/comptes/views.py`, `forms.py` | Tests dédiés d'administration manquants |
| FS-23 Profils et droits | Implémentée | `apps/core/permissions.py`, `apps/comptes` | `test_matrice_centralisee_refuse_les_droits_non_declares` |
| FS-24 Consulter activité globale | Implémentée par tableau Responsable | `apps/core/dashboard.py` | Test dédié manquant |
| FS-25 Validation des opérations sensibles | Implémentée pour factures, crédit, commandes, réception, inventaire, annulation et remise | `apps/validations/services.py` | `test_04`, `test_06`, `test_09`; scénarios sensibles incomplets |
| FS-26 Rapports ventes et stock | Implémentée avec CSV | `apps/core/reporting.py`, `report_views.py` | `test_11` rapport ventes; export/stock manquants |
| FS-27 Produits les plus vendus | Implémentée dans dashboard Responsable | `apps/core/dashboard.py` | Test dédié manquant |
| FS-28 Indicateurs Responsable | Implémentée | `apps/core/dashboard.py` | Test dédié manquant |

## Règles de gestion

| ID | État | Fichiers principaux | Test actuel |
|---|---|---|---|
| RG-01 Vente payée ou crédit autorisé | Implémentée | `apps/caisse/services.py`, `apps/validations/services.py` | `test_05`, `test_06` |
| RG-02 Facture validée avant encaissement | Implémentée | `apps/validations/services.py`, `apps/caisse/services.py` | `test_03`, `test_04`, `test_07` |
| RG-03 Commande validée avant transmission | Implémentée | `apps/approvisionnement/services.py`, `apps/validations/services.py` | `test_09` |
| RG-04 Créateur distinct du décideur | Implémentée dans le service, test négatif manquant | `apps/validations/services.py` | Test dédié manquant |
| RG-05 Vente ne consulte que ses ventes | Implémentée | `apps/ventes/selectors.py` | `test_10`, `test_11` |
| RG-06 Stock après opération validée | Implémentée | `apps/stock/services.py`, validations, caisse | `test_02`, `test_05`; inventaire non testé |
| RG-07 Stock suffisant sauf dérogation Responsable | Partielle : stock contrôlé, dérogation non disponible | `apps/ventes/services.py`, `apps/caisse/services.py` | Test insuffisance manquant |
| RG-08 Paiement rattaché; crédit réduit au fil des paiements | Implémentée | `apps/caisse/services.py` | `test_06`, `test_07`; versements partiels non testés |
| RG-09 Arrêt verrouille les opérations du jour | Partielle : verrou transactionnel de service, pas de trigger DB | `apps/caisse/services.py`, `RegistreCaisse` | `test_08` |
| RG-10 Facture validée non supprimable; annulation soumise | Implémentée dans les services; test d'annulation manquant | `apps/ventes/services.py`, `apps/validations/services.py` | Test dédié manquant |
| RG-11 Opérations importantes auditées | Implémentée par services et journal append-only | `apps/journal/services.py`, `apps/journal/models.py` | `test_empreinte_audit_est_append_only` |
| RG-12 Retours/livraisons hors périmètre | Respectée : aucun module de livraison/retour | Périmètre applicatif | Non applicable |
