# Guide utilisateur MatriX

## Première connexion

Ouvrir `http://127.0.0.1:8000/`, saisir l'identifiant et le mot de passe remis par l'administrateur, puis changer le mot de passe si le formulaire l'exige. Le Responsable et l'administrateur technique doivent ensuite configurer une application TOTP (Aegis, Google Authenticator, Microsoft Authenticator ou équivalent) et conserver les codes de secours hors de l'ordinateur.

## Vente

1. Ouvrir **Clients**, puis créer ou choisir un client.
2. Depuis sa fiche, créer un document : devis, pro forma ou facture.
3. Dans le brouillon, ajouter les produits, quantités et remise. Le stock est visible dans le catalogue.
4. Soumettre la facture au Responsable. Pour un client de type appel d'offres, l'option de demande de vente à crédit est proposée.
5. Après rejet, lire le motif et créer un nouveau document si une correction est nécessaire. Après validation, la Caisse peut encaisser.

Le profil Vente voit uniquement les documents qu'il a créés. Une remise supérieure au seuil configuré est soumise au Responsable. Le seuil vaut 0 tant que le montant exceptionnel n'est pas confirmé.

## Stock

Créer une catégorie et des produits depuis **Catalogue stock**. Un produit commence avec une quantité nulle; les quantités sont modifiées par une opération validée. **Inventaires** permet de créer un inventaire, enregistrer les comptages et soumettre les écarts au Responsable. **Approvisionnement** permet de créer un fournisseur, une commande et une réception partielle. Le stock ne change qu'après validation de la réception.

## Caisse

Dans **Caisse**, ouvrir une facture validée, saisir le montant et le moyen de paiement, puis confirmer. Le reçu s'affiche avec son numéro et peut être imprimé via Ctrl+P. Les paiements partiels sont réservés aux factures à crédit. La Caisse peut enregistrer une dépense avec son motif et effectuer l'arrêt journalier; après l'arrêt, les opérations de cette journée sont verrouillées par les services.

Les moyens Mobile Money et carte sont simulés. Aucune carte réelle ne doit être saisie. Les paiements mixtes sont désactivés par défaut.

## Responsable

Le tableau de bord réunit la file de validation, les encaissements, les créances, les écarts d'inventaire et les événements récents. Dans **Validations**, accepter une demande ou fournir un motif de refus. Le demandeur ne peut pas décider sa propre demande. L'annulation acceptée d'une vente déjà payée réintègre le stock et inscrit un remboursement en dépense de caisse.

## Rapports

Les liens **Rapport ventes**, **Rapport stock** et **Rapport caisse** sont affichés selon le rôle. Choisir une période puis exporter le rapport en CSV. Pour enregistrer la page en PDF, utiliser l'impression du navigateur et choisir **Enregistrer en PDF**. Un vendeur ne reçoit que ses propres données de vente; les chiffres globaux sont réservés au Responsable.

## Données de démonstration

Dans un environnement de développement, `python manage.py seed_demo` charge les produits, clients, fournisseurs et opérations fictives. Cette commande ne crée ni ne modifie de compte. Elle nécessite au moins un compte Vente et un compte Responsable déjà présents. Les objets de démonstration sont idempotents et portent le préfixe `DÉMO` dans leurs noms lorsqu'il y a lieu.
