# Cahier des charges fonctionnel et opérationnel

**Logiciel de gestion d'une entreprise de vente de matériaux de construction**

- Version : 2.0, version finale à valider
- Statut : à valider par l'entreprise
- Projet : Atelier IT

---

## 1. Contexte et objectifs

L'entreprise exerce une activité de vente et de négoce de matériaux de construction, notamment le ciment, le fer et le carrelage. Elle souhaite mettre en place un logiciel de gestion afin d'améliorer le suivi de ses activités commerciales, de ses stocks, de ses approvisionnements et de sa trésorerie.

Le suivi actuel des stocks repose sur des pratiques qui nécessitent une meilleure automatisation. L'entreprise souhaite également centraliser les informations relatives aux clients, aux ventes et aux paiements, tout en assurant un contrôle des opérations par le responsable.

Les objectifs du projet sont de :

- Automatiser la gestion des entrées et sorties de stock.
- Faciliter l'enregistrement et le suivi des ventes.
- Centraliser les informations relatives aux clients et aux fournisseurs.
- Assurer le suivi des ventes à crédit liées aux appels d'offres.
- Fiabiliser l'enregistrement des paiements et le contrôle de la caisse.
- Améliorer le suivi des approvisionnements.
- Permettre au responsable de superviser et de valider les opérations sensibles de l'entreprise.

## 2. Périmètre

| Domaine | Fonctionnalités incluses |
|---|---|
| Gestion des ventes | Enregistrement des ventes, devis, pro forma, remises, factures et documents commerciaux. |
| Gestion des stocks | Gestion des produits, entrées, sorties, consultation des quantités et inventaire. |
| Approvisionnement | Gestion des fournisseurs, préparation et validation des commandes, réception des marchandises. |
| Gestion des clients | Enregistrement des clients, historique des opérations et suivi des créances. |
| Caisse et trésorerie | Enregistrement des paiements, suivi des recettes et dépenses, arrêt de caisse. |
| Administration | Gestion des utilisateurs, des profils, des droits d'accès et supervision des activités. |
| Rapports | Production des rapports de vente et de stock. |

Hors périmètre initial :

- Gestion des livraisons.
- Gestion des retours de marchandises, conformément à la pratique actuelle.
- Tenue complète de la comptabilité générale, confiée à un cabinet externe.
- Gestion avancée d'une flotte de transport.

## 3. Acteurs et profils utilisateurs

Quatre profils métiers utilisent la plateforme. Chacun dispose de droits propres, afin de respecter la séparation entre la vente, la gestion du stock et la caisse.

| Profil | Rôle dans l'entreprise | Responsabilités principales sur la plateforme |
|---|---|---|
| Vente | Personnel commercial | Créer les factures, devis et pro forma ; enregistrer les ventes ; consulter le stock disponible. |
| Stock | Gestionnaire de stock | Gérer les produits, les entrées/sorties et l'inventaire ; préparer les commandes fournisseurs et enregistrer les réceptions. |
| Caisse | Caissier | Encaisser les paiements, enregistrer les mouvements de trésorerie, effectuer l'arrêt de caisse. |
| Responsable | Direction / responsable de l'entreprise | Superviser l'ensemble des services en consultation et valider les opérations importantes. |

Un administrateur technique (qui peut être le Responsable ou une personne désignée par lui) crée les comptes et attribue les profils.

## 4. Matrice des droits d'accès

### 4.1. Matrice par profil et par module

| Profil | Factures | Approvisionnement | Trésorerie (caisse) |
|---|---|---|---|
| Vente | G* | L | – |
| Stock | L | G | – |
| Caisse | L | – | G |
| Responsable | L | L | L |

Légende :

- **G** : gestion (créer, consulter, modifier, et supprimer sous conditions, voir règle RG-10).
- **L** : lecture seule.
- **–** : aucun accès.
- **\*** : l'utilisateur peut voir uniquement ses propres ventes.

### 4.2. Droit de validation

Le profil Responsable est en lecture sur tous les modules, mais il détient seul le droit de validation : il valide les opérations importantes avant leur exécution (voir section 5). Ce droit est distinct de la gestion (G) et ne peut être donné aux autres profils.

### 4.3. Règles d'application des droits

- Chaque utilisateur n'accède qu'aux écrans et aux actions autorisés par son profil ; toute action non autorisée est bloquée et peut être journalisée.
- Le profil Vente ne voit que les factures qu'il a lui-même créées ; le Stock, la Caisse et le Responsable voient l'ensemble des factures.
- Le profil Vente consulte les quantités en stock (lecture) afin de vérifier les disponibilités avant une vente, sans pouvoir les modifier.
- Le profil Stock consulte les factures (lecture) pour préparer les sorties de marchandises, mais ne peut ni les créer ni les modifier.
- Le profil Caisse consulte les factures (lecture) pour les encaisser, mais ne peut ni les créer ni les modifier.

## 5. Circuit de validation : qui valide quoi ?

| Opération | Initiée par | Validée par | Résultat après validation |
|---|---|---|---|
| Facture de vente | Vente | Responsable | La facture peut être encaissée par la Caisse. |
| Commande fournisseur | Stock | Responsable | La commande peut être transmise au fournisseur. |
| Vente à crédit (appel d'offres) | Vente | Responsable | La vente est enregistrée avec un montant restant dû. |
| Opération sensible (annulation, suppression, remise exceptionnelle, écart d'inventaire) | Profil concerné | Responsable | L'opération est exécutée et tracée. |

**Principe général :** le profil qui crée une opération ne la valide jamais lui-même. Aucune opération soumise à validation n'est exécutée tant que le Responsable ne l'a pas validée ; en cas de refus, l'opération est rejetée avec un motif.

## 6. Fonctions de service

### 6.1. Gestion des ventes (profil Vente)

- **FS-01** Enregistrer les ventes et les produits concernés.
- **FS-02** Consulter les disponibilités en stock avant une vente.
- **FS-03** Établir des devis, des factures pro forma et des factures.
- **FS-04** Appliquer des remises en pourcentage ou en montant forfaitaire.
- **FS-05** Soumettre chaque facture à la validation du Responsable.
- **FS-06** Identifier les ventes à crédit liées aux appels d'offres et suivre les montants restant dus.
- **FS-07** Consulter uniquement ses propres ventes.

### 6.2. Gestion des stocks (profil Stock)

- **FS-08** Enregistrer les produits, leurs catégories, leurs unités et leurs prix.
- **FS-09** Enregistrer les entrées et sorties de marchandises.
- **FS-10** Actualiser les quantités disponibles après validation des opérations.
- **FS-11** Consulter l'état du stock et son historique.
- **FS-12** Effectuer des inventaires et identifier les éventuels écarts.

### 6.3. Approvisionnement (profil Stock, validation par le Responsable)

- **FS-13** Enregistrer les informations des fournisseurs.
- **FS-14** Préparer les commandes de marchandises.
- **FS-15** Soumettre les commandes à la validation du Responsable.
- **FS-16** Enregistrer les marchandises réceptionnées et signaler les différences éventuelles.

### 6.4. Gestion de la caisse (profil Caisse)

- **FS-17** Enregistrer les encaissements en espèces, Mobile Money et par carte.
- **FS-18** Permettre, si validé, la combinaison de plusieurs moyens de paiement.
- **FS-19** Enregistrer les mouvements de trésorerie (recettes et dépenses).
- **FS-20** Générer les reçus de paiement.
- **FS-21** Effectuer l'arrêt quotidien de caisse et consulter les montants encaissés.

### 6.5. Administration et supervision (Responsable / administrateur)

- **FS-22** Créer et gérer les comptes utilisateurs.
- **FS-23** Attribuer les profils et les droits selon la matrice de la section 4.
- **FS-24** Permettre au Responsable de consulter les activités de l'ensemble des services.
- **FS-25** Soumettre les opérations importantes à la validation du Responsable avant leur exécution.

### 6.6. Rapports

- **FS-26** Produire des rapports de ventes et de stocks.
- **FS-27** Identifier les produits les plus vendus par mois.
- **FS-28** Permettre au Responsable de consulter les indicateurs de l'activité.

## 7. Spécifications opérationnelles

### 7.1. Processus de vente et d'encaissement

1. Vente consulte le stock disponible, puis crée la facture (produits, quantités, remises) au statut *Brouillon*.
2. Vente soumet la facture : statut *En attente de validation*.
3. Responsable valide ou rejette la facture (avec motif) : statut *Validée* ou *Rejetée*.
4. Caisse consulte la facture validée et enregistre le paiement (espèces, Mobile Money ou carte) ; un reçu est généré.
5. Une fois le paiement enregistré, la vente est considérée comme validée (statut *Payée*) et la sortie de stock correspondante est enregistrée.
6. Exception, vente à crédit : réservée aux appels d'offres. Le Responsable valide la vente à crédit ; la facture porte le statut *À crédit* avec un montant restant dû, jusqu'au paiement complet (statut *Soldée*).

### 7.2. Processus d'approvisionnement

1. Stock constate un besoin et prépare une commande fournisseur : statut *Brouillon*.
2. Stock soumet la commande : statut *En attente de validation*.
3. Responsable valide ou rejette la commande.
4. À la livraison, Stock enregistre les marchandises reçues et signale tout écart avec la commande.
5. Le stock est actualisé après validation de la réception.

### 7.3. Processus de caisse

1. Caisse enregistre chaque encaissement et chaque dépense, associés à une facture ou à un motif.
2. En fin de journée, Caisse effectue l'arrêt de caisse : le système totalise les encaissements par moyen de paiement.
3. Responsable consulte l'arrêt de caisse et les mouvements de trésorerie.

### 7.4. Statuts des documents

| Document | Statuts possibles |
|---|---|
| Facture de vente | Brouillon → En attente de validation → Validée → Payée ; ou À crédit → Soldée ; ou Rejetée |
| Commande fournisseur | Brouillon → En attente de validation → Validée → Réceptionnée ; ou Rejetée |
| Inventaire | En cours → Écarts identifiés → Validé |

### 7.5. Règles de gestion

- **RG-01** Une vente n'est considérée comme validée qu'après paiement ; la vente à crédit est une exception réservée aux appels d'offres.
- **RG-02** Toute facture est soumise à la validation du Responsable avant encaissement.
- **RG-03** Toute commande fournisseur est soumise à la validation du Responsable avant d'être transmise.
- **RG-04** La personne qui crée une opération ne peut pas la valider elle-même.
- **RG-05** Le profil Vente ne consulte que ses propres ventes.
- **RG-06** Les quantités en stock ne sont modifiées qu'après validation de l'opération concernée (réception, vente payée, inventaire).
- **RG-07** Une vente ne peut être enregistrée que si le stock disponible est suffisant, sauf décision contraire du Responsable.
- **RG-08** Un paiement est toujours rattaché à une facture ; en cas de vente à crédit, chaque paiement partiel réduit le montant restant dû.
- **RG-09** Les opérations de caisse d'une journée sont totalisées à l'arrêt de caisse ; une fois l'arrêt effectué, elles ne sont plus modifiables.
- **RG-10** Une facture validée ou payée ne peut pas être supprimée ; toute correction passe par une annulation soumise au Responsable.
- **RG-11** Les opérations importantes (validation, annulation, modification sensible) sont tracées avec l'utilisateur, la date et l'heure.
- **RG-12** Les retours de marchandises et les livraisons ne sont pas gérés par le logiciel.

## 8. Contraintes

- **Organisationnelles :** respecter la séparation des fonctions commerciales, de gestion des stocks et de caisse.
- **Hiérarchiques :** les opérations concernées doivent être soumises à la validation du Responsable avant exécution.
- **Fonctionnelles :** une vente est considérée comme validée après paiement ; les ventes à crédit constituent une exception réservée aux appels d'offres.
- **Gestion des accès :** chaque métier dispose de droits spécifiques définis par la matrice de la section 4 (création, consultation, modification et suppression).
- **Comptables :** la comptabilité générale reste assurée par un cabinet externe.
- **Opérationnelles :** le logiciel ne prend pas en charge la gestion des livraisons dans son périmètre initial.
- **Caisse :** le montant de 200 000 mentionné lors des échanges doit être clarifié avant son éventuel paramétrage.

## 9. Exigences non fonctionnelles

- **Accessibilité :** être accessible via Internet.
- **Disponibilité des informations :** permettre la consultation des opérations et des mises à jour en temps réel.
- **Sécurité :** authentification des utilisateurs, protection des données et limitation des accès selon les profils.
- **Ergonomie :** proposer une interface simple, compréhensible et adaptée aux différents métiers.
- **Fiabilité :** garantir la cohérence des données relatives aux ventes, aux stocks et aux paiements.
- **Traçabilité :** conserver un historique des opérations importantes (qui, quoi, quand), sous réserve de validation.
- **Sauvegarde :** prévoir un mécanisme de sauvegarde et de restauration des données.
- **Compatibilité :** être adapté aux équipements utilisés par l'entreprise, à confirmer.

## 10. Hypothèses et points à confirmer

| N° | Point | Proposition retenue en attendant |
|---|---|---|
| 1 | Signification exacte de « G » dans la matrice | Gestion = créer, consulter, modifier, supprimer sous conditions (RG-10). |
| 2 | Droit du profil Vente sur les factures | Gestion limitée à ses propres ventes (G*). |
| 3 | Sortie de stock lors d'une vente | Enregistrée automatiquement lorsque la vente est payée (ou validée à crédit). |
| 4 | Montant de 200 000 évoqué pour la caisse | À clarifier avec l'entreprise (seuil de validation, fonds de caisse ou autre). |
| 5 | Combinaison de plusieurs moyens de paiement | À valider par l'entreprise. |
| 6 | Étendue de l'historique des opérations | À valider par l'entreprise. |
| 7 | Équipements utilisés par l'entreprise | À confirmer. |

## 11. Livrables et recette

### 11.1. Livrables attendus

- Le logiciel de gestion fonctionnel.
- Le code source et les éléments nécessaires à son déploiement.
- Le guide d'utilisation destiné aux différents profils.
- La documentation technique du système.
- Le rapport de tests et de validation.

### 11.2. Recette et critères d'acceptation

La recette consiste à vérifier le bon fonctionnement des principales fonctionnalités à travers des scénarios représentatifs de l'activité de l'entreprise.

| Test | Profil testeur | Résultat attendu |
|---|---|---|
| Création d'un produit | Stock | Le produit est enregistré et consultable. |
| Réception de marchandises | Stock | Le stock est actualisé après validation. |
| Création et soumission d'une facture | Vente | La facture passe au statut « En attente de validation ». |
| Validation d'une facture | Responsable | La facture devient encaissable par la Caisse. |
| Enregistrement d'une vente | Vente, Caisse | La vente est validée après paiement et le stock est mis à jour. |
| Vente à crédit liée à un appel d'offres | Vente, Responsable | Le montant restant dû est enregistré et consultable. |
| Enregistrement d'un paiement | Caisse | Le paiement est associé à la vente correspondante et un reçu est généré. |
| Arrêt de caisse | Caisse | Les encaissements sont totalisés et consultables par le Responsable. |
| Validation d'une commande fournisseur | Stock, Responsable | La commande suit le circuit de validation défini. |
| Gestion des droits | Tous | Chaque utilisateur accède uniquement aux opérations autorisées par la matrice (ex. Vente ne voit que ses ventes, Caisse ne peut pas créer de facture). |
| Consultation des rapports | Responsable | Les rapports de ventes et de stocks sont correctement générés. |

La recette sera considérée comme satisfaisante lorsque les fonctionnalités prévues seront opérationnelles et conformes aux besoins validés par l'entreprise.

## 12. Validation du cahier des charges

| Partie | Nom et signature | Date |
|---|---|---|
| Représentant de l'entreprise | | |
| Responsable métier | | |
| Équipe projet | | |
