# PROMPT CODEX : Atelier IT, logiciel de gestion d'une entreprise de matériaux de construction

> Documents de référence à placer dans le dépôt avant de lancer Codex :
> `docs/cahier_des_charges.md` (version texte, source de vérité) et `docs/cahier_des_charges.pdf` (original).

---

## 1. Rôle et mission

Tu es un ingénieur logiciel senior full-stack (Python/Django), avec une forte exigence en **sécurité applicative** et en **design UI/UX**.

Ta mission : concevoir et développer **de bout en bout** l'application web décrite dans `docs/cahier_des_charges.md`. Lis ce fichier en entier avant d'écrire la moindre ligne de code. Il est la **source de vérité fonctionnelle**.

Le résultat attendu est une application de qualité professionnelle, prête à être présentée à une entreprise : pas une maquette, pas un prototype jetable.

### Ordre de priorité des critères
1. Conformité fonctionnelle au cahier des charges (circuits de validation, règles RG-01 à RG-12, matrice des droits).
2. Sécurité.
3. Intégrité et cohérence des données (ventes, stocks, paiements).
4. Qualité de l'interface (UI/UX).
5. Maintenabilité et tests.

### Règles de décision
- En cas d'ambiguïté, applique d'abord la « proposition retenue » de la section 10 du cahier. Sinon, choisis l'hypothèse la plus prudente côté sécurité et rends-la **paramétrable**.
- Consigne chaque hypothèse dans `docs/HYPOTHESES.md` (point, choix retenu, raison, où modifier).
- Ne pose pas de question bloquante : avance, documente, continue.
- **Reste dans le périmètre.** Interdit : livraisons, retours de marchandises, comptabilité générale, flotte de transport (RG-12 et section 2). Ne les ajoute pas, même « pour bien faire ».

---

## 2. Stack technique imposée

| Couche | Choix |
|---|---|
| Langage | Python 3.12+ |
| Framework | Django 5.2 LTS (templates côté serveur, pas de SPA) |
| Base de données | PostgreSQL 16 (via `docker-compose`) ; SQLite acceptée en repli via `DATABASE_URL` pour un démarrage rapide |
| Front | Tailwind CSS (via `django-tailwind-cli`, binaire autonome, pas de Node requis) + HTMX (`django-htmx`) + Alpine.js (**build CSP**) |
| Icônes | Lucide, en sprite SVG auto-hébergé |
| Graphiques | Chart.js, auto-hébergé |
| Police | Inter (variable), auto-hébergée |
| PDF | WeasyPrint (factures, devis, pro forma, reçus, arrêt de caisse) |
| Config | `django-environ` (`.env`, jamais versionné ; fournir `.env.example`) |
| Serveur | Gunicorn + WhiteNoise ; reverse proxy (Nginx ou Caddy) documenté |
| Qualité | `ruff`, `pytest` + `pytest-django`, `coverage`, `bandit`, `pip-audit`, `pre-commit` |
| Sécurité | `argon2-cffi`, `django-axes`, `django-csp`, `django-otp` (TOTP), `django-ratelimit` |

Contraintes :
- **Aucune ressource externe au runtime** (pas de CDN, pas de police Google) : tout est auto-hébergé afin de pouvoir appliquer une CSP stricte.
- Dépendances **épinglées** (`requirements.txt` généré avec hashes ou `uv.lock`).
- Interface **en français**. Noms de modèles et de champs en français, en `snake_case`, sans accents, alignés sur le MCD de la section 4.

---

## 3. Architecture

```
atelier_it/
├── config/                  # settings (base.py, dev.py, prod.py), urls, wsgi
├── apps/
│   ├── comptes/             # utilisateurs, profils, connexion, 2FA, gestion des comptes
│   ├── clients/             # clients et suivi des créances
│   ├── stock/               # catégories, produits, mouvements, inventaires
│   ├── ventes/              # devis, pro forma, factures, lignes, remises
│   ├── approvisionnement/   # fournisseurs, commandes, réceptions
│   ├── caisse/              # paiements, mouvements de caisse, arrêt de caisse, reçus
│   ├── validations/         # file de validation du Responsable, demandes d'opérations sensibles
│   ├── rapports/            # rapports, indicateurs, exports
│   ├── journal/             # traçabilité (qui, quoi, quand), append-only
│   └── core/                # utilitaires, mixins, permissions, composants UI, paramètres
├── templates/               # base, composants réutilisables (partials), pages
├── static/                  # css, js, fonts, icons (auto-hébergés)
├── docs/
├── tests/
├── scripts/                 # sauvegarde, restauration, seed
├── docker-compose.yml
├── Dockerfile
├── Makefile
└── AGENTS.md
```

Principes d'architecture :
- **Vues minces.** Toute la logique métier vit dans `services.py` (écritures, transitions d'état) et `selectors.py` (lectures filtrées par profil). Les vues ne contiennent ni règle métier ni requête complexe.
- **Chaque transition d'état** est une fonction de service unique, exécutée dans `transaction.atomic()`, qui : vérifie la permission, vérifie la transition autorisée, applique la règle de gestion concernée, écrit le journal. Aucune transition ne se fait par simple affectation de `statut` ailleurs.
- **Machines à états explicites** (dictionnaire de transitions autorisées par modèle). Toute transition non listée lève une exception métier.
- Exceptions métier dédiées (`RegleMetierError`, `PermissionMetierError`, `StockInsuffisantError`, etc.), converties en messages clairs pour l'utilisateur.
- Un fichier `AGENTS.md` à la racine résume ces conventions et les commandes (`make test`, `make lint`, `make run`, `make seed`) pour les sessions Codex suivantes.

---

## 4. Modèle de données (MCD à respecter)

Montants en FCFA (XOF), `DecimalField(decimal_places=0)`, arrondi « half up » centralisé dans une fonction unique. **Aucun `float` pour l'argent.** Quantités en `DecimalField(max_digits=12, decimal_places=3)` (sacs, tonnes, barres, m², pièces). La devise et le format sont des paramètres.

| Entité | Champs principaux |
|---|---|
| **Utilisateur** | nom complet, identifiant, e-mail, profil (`VENTE`, `STOCK`, `CAISSE`, `RESPONSABLE`), actif, doit_changer_mdp, dernier_acces |
| **Client** | nom, téléphone, adresse, type (`PARTICULIER`, `APPEL_OFFRES`) |
| **Categorie** | libellé |
| **Produit** | désignation, catégorie, unité, prix_unitaire, quantite_stock, seuil_alerte, actif |
| **Facture** | numéro unique, type (`DEVIS`, `PRO_FORMA`, `FACTURE`), date, client, créateur, validateur (nullable), date_validation, statut, motif_rejet, remise globale (type + valeur), montant_total, est_a_credit, montant_restant_du |
| **LigneFacture** | facture, produit, quantité, prix_applique, remise_ligne |
| **Paiement** | facture, montant, moyen (`ESPECES`, `MOBILE_MONEY`, `CARTE`), référence_transaction, numero_recu, date, caissier, arret_caisse (nullable) |
| **Fournisseur** | nom, téléphone, adresse |
| **CommandeFournisseur** | numéro, fournisseur, créateur, validateur (nullable), date, statut, motif_rejet |
| **LigneCommande** | commande, produit, quantité_commandée, prix_achat |
| **Reception** | commande, date, statut, validateur (nullable) |
| **LigneReception** | réception, produit, quantité_reçue, écart |
| **MouvementStock** | produit, type (`ENTREE`, `SORTIE`, `AJUSTEMENT`), quantité, date, motif, référence d'origine (facture, réception ou inventaire), utilisateur |
| **Inventaire** | date, statut (`EN_COURS`, `ECARTS_IDENTIFIES`, `VALIDE`), créateur, validateur |
| **LigneInventaire** | inventaire, produit, qté_théorique, qté_comptée, écart |
| **MouvementCaisse** | type (`RECETTE`, `DEPENSE`), montant, motif, facture liée (optionnelle), date, utilisateur, arret_caisse (nullable) |
| **ArretCaisse** | date, totaux par moyen de paiement, total général, caissier |
| **DemandeValidation** | type (voir 5.5), objet concerné, demandeur, motif de la demande, statut (`EN_ATTENTE`, `ACCEPTEE`, `REFUSEE`), validateur, motif de décision, dates |
| **JournalAudit** | date_heure, utilisateur, action, objet (type + id), détails (JSON), adresse IP, empreinte chaînée |
| **ParametresEntreprise** (singleton) | nom, adresse, téléphone, devise, seuil_remise_exceptionnelle, paiement_mixte_actif, seuil_caisse (point 4 du cahier), durée_historique, mentions légales des documents |

Contraintes en base (pas seulement dans le code) : `CheckConstraint` (quantités et montants positifs, `montant_restant_du >= 0`, `quantite_stock >= 0`), clés étrangères en `PROTECT`, unicité des numéros de documents et des numéros de reçu, index sur les champs de filtrage (statut, date, créateur).

---

## 5. Règles métier et machines à états

### 5.1 Facture de vente (cahier 7.1 et 7.4)
```
BROUILLON → EN_ATTENTE_VALIDATION → VALIDEE → PAYEE
                                  → REJETEE (motif obligatoire)
                                  → A_CREDIT → SOLDEE   (appel d'offres uniquement)
(VALIDEE | PAYEE | A_CREDIT | SOLDEE) → ANNULEE   (via demande validée par le Responsable, RG-10)
```
- Création et édition tant que `BROUILLON` : profil **Vente** uniquement, sur **ses propres** factures (RG-05).
- Soumission : contrôle du stock disponible (RG-07), calcul des totaux côté serveur, attribution du numéro.
- Validation / rejet : **Responsable uniquement**, jamais le créateur (RG-04). Rejet = motif obligatoire.
- Encaissement : **Caisse uniquement**, uniquement sur facture `VALIDEE` (RG-02). Quand la somme des paiements couvre le total, passage à `PAYEE` et **sortie de stock automatique et atomique** (RG-01, RG-06).
- Vente à crédit : autorisée uniquement si le client est de type `APPEL_OFFRES`. Le Responsable valide, la facture passe `A_CREDIT`, la sortie de stock est enregistrée, `montant_restant_du` = total. Chaque paiement partiel le réduit (RG-08) ; à zéro, la facture passe `SOLDEE`.
- Paiement partiel interdit sur une facture hors crédit. Plusieurs moyens de paiement sur une même facture seulement si `paiement_mixte_actif` (FS-18), sinon un seul moyen.
- Une facture `VALIDEE`, `PAYEE`, `A_CREDIT` ou `SOLDEE` n'est **jamais supprimable** ni modifiable (RG-10) : seule l'annulation passe, via une `DemandeValidation`.
- **Devis et pro forma** : pas de circuit de validation ni d'encaissement ; ils sont convertibles en facture (nouveau brouillon pré-rempli, lien conservé). Numérotation distincte (`DEV-`, `PRO-`, `FAC-AAAA-00001`).

### 5.2 Commande fournisseur et réception (cahier 7.2)
```
BROUILLON → EN_ATTENTE_VALIDATION → VALIDEE → RECEPTIONNEE
                                  → REJETEE (motif obligatoire)
```
- Création et soumission : **Stock**. Validation ou rejet : **Responsable** (RG-03, RG-04).
- Réception : saisie des quantités reçues par ligne, écart calculé et signalé (FS-16). **Le stock n'est actualisé qu'après validation de la réception** (RG-06). Hypothèse à consigner : la réception est validée par le Responsable ; si un écart existe, le motif est obligatoire.
- Réceptions partielles autorisées (plusieurs réceptions pour une commande) ; la commande passe `RECEPTIONNEE` quand tout est reçu.

### 5.3 Inventaire (cahier 7.4)
`EN_COURS` → `ECARTS_IDENTIFIES` → `VALIDE`. Le Stock saisit les quantités comptées ; les écarts sont calculés ; **le Responsable valide les écarts**, ce qui crée des `MouvementStock` de type `AJUSTEMENT`.

### 5.4 Caisse (cahier 7.3)
- Chaque encaissement et chaque dépense est enregistré et associé à une facture ou à un motif.
- **Arrêt de caisse** : totalise par moyen de paiement ; une fois effectué, les opérations de la journée sont **verrouillées** (RG-09) au niveau service **et** base. Un seul arrêt par jour.
- Le Responsable consulte les arrêts et les mouvements en lecture seule.
- Le « montant de 200 000 » est **non défini** : crée le paramètre `seuil_caisse`, désactivé par défaut, sans comportement tant qu'il n'est pas clarifié.

### 5.5 Opérations sensibles (cahier 5)
Une `DemandeValidation` est obligatoire pour : annulation de facture, suppression autorisée, remise exceptionnelle (au-delà de `seuil_remise_exceptionnelle`), écart d'inventaire, dérogation de stock insuffisant (RG-07). **Rien ne s'exécute avant l'acceptation du Responsable** ; le refus exige un motif. Le demandeur ne peut jamais être le décideur.

### 5.6 Concurrence et intégrité (obligatoire)
- Toute modification de stock : `transaction.atomic()` + `select_for_update()` sur les produits concernés + mise à jour par expression `F()`. Deux ventes simultanées ne doivent **jamais** rendre le stock négatif.
- Les paiements sont **idempotents** : un double clic ou un rejeu de requête ne crée pas deux paiements (clé d'idempotence par formulaire).
- Numérotation sans doublon, sûre en concurrence (séquence base de données ou verrou).
- Écris des tests de concurrence (threads, PostgreSQL).

---

## 6. Rôles et permissions

Implémente la matrice du cahier (section 4) de façon **centralisée et déclarative**, par exemple `core/permissions.py` avec un mixin de vue et un décorateur, plus des filtres de queryset.

| Profil | Factures | Approvisionnement | Caisse | Stock (consultation) | Validation |
|---|---|---|---|---|---|
| Vente | Gestion de **ses propres** factures | Lecture | Aucun | Lecture | Non |
| Stock | Lecture | Gestion | Aucun | Gestion | Non |
| Caisse | Lecture | Aucun | Gestion | Lecture des factures | Non |
| Responsable | Lecture | Lecture | Lecture | Lecture | **Oui, seul** |

Règles :
- **Refus par défaut** : toute vue exige une déclaration explicite de profils autorisés ; une vue sans déclaration est refusée (test automatisé qui parcourt toutes les URL).
- Filtrage **au niveau du queryset** (profil Vente = `créateur=request.user`), pas seulement masquage d'éléments dans l'interface. Un accès à l'objet d'un autre utilisateur renvoie 404 (pas 403, pour ne pas révéler l'existence).
- Le droit de validation est distinct du droit de gestion et ne peut pas être attribué aux autres profils.
- Gestion des comptes (FS-22, FS-23) : écrans dédiés pour l'administrateur technique (le Responsable ou une personne désignée via un indicateur `est_admin_technique`). Le Django admin est **désactivé en production** ou limité à un super-utilisateur, sur une URL non standard.
- Toute action refusée est journalisée (cahier 4.3).

---

## 7. Sécurité : exigences non négociables

Vise le niveau **OWASP ASVS 2** et couvre l'**OWASP Top 10**. Chaque point ci-dessous doit être implémenté **et** testé.

### 7.1 Authentification et sessions
- Hachage des mots de passe **Argon2** ; validateurs : longueur ≥ 12, liste de mots de passe courants, similarité avec l'identifiant, pas uniquement numérique.
- **Verrouillage anti-force brute** (`django-axes`) : 5 échecs, blocage 15 minutes, par couple identifiant + IP ; message d'erreur **générique** (pas d'énumération d'utilisateurs).
- **Double authentification TOTP** (`django-otp`) : obligatoire pour le Responsable et l'administrateur technique, optionnelle pour les autres profils, avec codes de secours.
- Changement de mot de passe obligatoire à la première connexion ; réinitialisation uniquement par l'administrateur (pas de lien de récupération par e-mail ouvert).
- Sessions : cookies `Secure`, `HttpOnly`, `SameSite=Lax`, expiration après 30 min d'inactivité, **régénération de l'identifiant de session à la connexion**, déconnexion côté serveur, invalidation des sessions au changement de mot de passe.
- Limitation de débit (`django-ratelimit`) sur la connexion, le changement de mot de passe et les actions d'écriture sensibles.

### 7.2 Autorisation
- Contrôle d'accès **côté serveur sur chaque requête**, sur chaque objet (anti-IDOR). Jamais de confiance envers les données du client : le profil, le créateur, les montants, les prix, le statut et les totaux sont **recalculés ou imposés côté serveur**.
- Identifiants d'objets exposés dans les URL : pas de séquences devinables pour les documents sensibles (utilise des UUID ou le numéro de document, avec vérification d'appartenance).
- Séparation des fonctions imposée dans le code, pas seulement dans les menus (RG-04 : test qui prouve qu'un créateur ne peut pas valider sa propre opération, y compris en forgeant la requête).

### 7.3 Protection des données et des entrées
- ORM uniquement : **aucune requête SQL concaténée**. Si du SQL brut est indispensable, requêtes paramétrées et justification en commentaire.
- Échappement automatique des templates conservé ; `|safe` et `mark_safe` interdits sauf cas justifié et documenté.
- Validation stricte des formulaires côté serveur (types, bornes, longueurs, énumérations). Aucune carte bancaire réelle n'est collectée ni stockée : le moyen « carte » ne stocke qu'une référence de simulation.
- Secrets exclusivement dans l'environnement ; `.env` ignoré par Git ; `SECRET_KEY` unique par environnement ; aucun secret dans le dépôt ni dans les logs.
- Données personnelles minimales (nom, téléphone, adresse des clients) ; pas de données sensibles dans les URL ni les messages d'erreur.

### 7.4 Configuration de production
- `DEBUG=False`, `ALLOWED_HOSTS` explicite, `CSRF_TRUSTED_ORIGINS` explicite.
- `SECURE_SSL_REDIRECT`, **HSTS** (1 an, `includeSubDomains`), `SECURE_CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS=DENY`, `Referrer-Policy: same-origin`, `Permissions-Policy` restrictive, `Cross-Origin-Opener-Policy`.
- **CSP stricte** via `django-csp` : `default-src 'self'`, pas de `unsafe-inline` ni `unsafe-eval` (c'est pourquoi on utilise le build CSP d'Alpine et aucun JavaScript inline), `frame-ancestors 'none'`, `form-action 'self'`, `object-src 'none'`.
- CSRF actif partout, y compris sur les requêtes HTMX (en-tête `X-CSRFToken` injecté globalement).
- `python manage.py check --deploy` doit passer **sans avertissement** ; ajoute-le à la CI.
- Pages d'erreur 400, 403, 404 et 500 personnalisées, sans fuite d'information technique.

### 7.5 Traçabilité et audit (RG-11)
- `JournalAudit` en **ajout seul** : `save()` n'autorise que la création, `delete()` et la mise à jour lèvent une exception, aucune interface d'édition. Permissions de base de données restreintes à `INSERT` et `SELECT` si possible.
- **Chaînage d'empreintes** : chaque entrée stocke le hachage (SHA-256) de ses données et de l'empreinte de l'entrée précédente ; une commande `verify_audit_chain` détecte toute altération.
- Journalise : connexions (réussies et échouées), déconnexions, verrouillages, validations, rejets, annulations, modifications sensibles, refus de permission, arrêts de caisse, changements de droits. Chaque entrée contient qui, quoi, quand, sur quel objet, depuis quelle IP.
- Aucune donnée sensible (mots de passe, jetons, secrets 2FA) dans les logs. Logs applicatifs structurés (JSON) avec rotation.

### 7.6 Sauvegarde, restauration, chaîne d'approvisionnement
- Commandes `manage.py backup` et `manage.py restore` (dump PostgreSQL daté, compressé, avec vérification d'intégrité), plus un exemple de tâche cron et une procédure de restauration testée dans la documentation.
- `pip-audit` et `bandit` sans vulnérabilité connue non traitée ; `pre-commit` avec détection de secrets.
- Dépendances minimales et épinglées ; pas de paquet abandonné.

---

## 8. Design UI/UX

### 8.1 Direction artistique
Une interface de **back-office moderne, sobre et dense**, dans l'esprit des tableaux de bord professionnels (Linear, Stripe Dashboard) : hiérarchie typographique nette, beaucoup d'air, peu de couleurs, aucune décoration gratuite. L'ambiance doit évoquer le sérieux et la solidité du secteur de la construction. Évite l'aspect « template générique » : choisis une identité cohérente et applique-la partout.

**Design tokens** (variables CSS, définis une seule fois et réutilisés partout) :
- Neutres : échelle slate/zinc ; fond de page très clair, surfaces blanches, bordures fines.
- Couleur primaire : un bleu ardoise profond ; **couleur d'accent chaude** (ambre/orange brique) réservée aux actions principales et aux repères importants.
- Couleurs sémantiques : succès, avertissement, danger, information, avec variantes claires pour les badges.
- Typographie : Inter, échelle modulaire (12/14/16/20/24/32), chiffres **tabulaires** pour tous les montants et quantités.
- Rayons (6/10/14 px), ombres très légères, espacement sur une grille de 4 px.
- **Mode clair et mode sombre** (préférence système + bascule mémorisée).

### 8.2 Structure et navigation
- Disposition : **barre latérale** repliable + barre supérieure (recherche globale, notifications de validation, menu utilisateur, bascule de thème). Le menu n'affiche **que** les modules autorisés par le profil.
- Fil d'Ariane, titres de page cohérents, actions principales toujours à la même place (en haut à droite).
- Recherche globale (`Ctrl/Cmd + K`) : produits, clients, factures, selon les droits.
- Responsive **tablette d'abord** (les équipements de l'entreprise sont à confirmer), puis mobile et grand écran. Tableaux adaptatifs (cartes empilées sur petit écran).

### 8.3 Composants (réutilisables, dans `templates/components/`)
Boutons (primaire, secondaire, danger, fantôme, états chargement/désactivé), champs de formulaire avec aide et erreur en ligne, sélecteurs avec recherche, tableaux (tri, filtres, pagination, sélection, export), badges de statut, cartes de statistiques (KPI), onglets, fenêtres modales de confirmation, notifications temporaires (toasts), états vides illustrés avec action suggérée, squelettes de chargement, barre de progression du circuit de validation (frise des statuts), chronologie d'historique d'un document.

**Badges de statut** : couleur **et** icône **et** libellé (jamais la couleur seule). Une table unique statut → (libellé, couleur, icône) dans le code.

### 8.4 Interactions
- HTMX pour : filtrage et pagination des listes sans rechargement, recalcul des totaux, formulaires en ligne, mise à jour du compteur de validations en attente (rafraîchissement périodique léger pour le « temps réel » du cahier, sans WebSocket).
- **Création de facture** (écran le plus important) : recherche produit instantanée avec **disponibilité du stock en direct** (FS-02), lignes dynamiques (ajout, suppression, clavier), sous-totaux, remise (pourcentage ou montant forfaitaire) et **total recalculés à chaque modification**, alerte immédiate si stock insuffisant, enregistrement automatique du brouillon, bouton « Soumettre au Responsable » avec récapitulatif de confirmation.
- **File de validation du Responsable** : liste priorisée, aperçu du document dans un panneau latéral, boutons Valider / Rejeter, **motif obligatoire** au rejet, mise en évidence des remises exceptionnelles et des écarts. Traitement rapide au clavier.
- **Écran de caisse** : conçu pour la rapidité et l'absence d'erreur : file des factures à encaisser, gros montants lisibles, choix du moyen de paiement par grands boutons, calcul du rendu de monnaie en espèces, confirmation claire, génération du reçu en un clic, impression directe.
- Actions destructives ou sensibles : toujours une confirmation explicite qui rappelle la conséquence ; jamais de suppression silencieuse.
- Retour d'information immédiat sur chaque action (toast, état du bouton, indicateur de progression). Messages d'erreur **humains, précis et actionnables**, en français.
- Formats français : `1 250 000 FCFA`, dates `22/12/2026`, heures sur 24 h.

### 8.5 Tableaux de bord par profil
| Profil | Contenu |
|---|---|
| **Vente** | Mes ventes du jour et du mois, mes factures par statut, brouillons à finir, factures rejetées avec motif visible |
| **Stock** | Produits sous seuil d'alerte, commandes à réceptionner, derniers mouvements, inventaires en cours |
| **Caisse** | Factures à encaisser, encaissements du jour par moyen de paiement, état de l'arrêt de caisse |
| **Responsable** | File de validation (compteur), chiffre d'affaires jour et mois, créances à crédit, produits les plus vendus par mois, écarts d'inventaire, activité par service, derniers événements du journal |

### 8.6 Accessibilité et performance
- Conformité **WCAG 2.2 AA** : contraste suffisant, navigation complète au clavier, focus visible, libellés associés aux champs, rôles ARIA là où c'est utile, zones cliquables ≥ 44 px, `prefers-reduced-motion` respecté.
- HTML sémantique, titres hiérarchisés, `lang="fr"`.
- Performance : pagination serveur, `select_related`/`prefetch_related` systématiques (aucun N+1, vérifié par test), assets compressés et mis en cache avec empreinte.
- **Documents imprimables** : factures, devis, pro forma, reçus et arrêt de caisse avec une mise en page professionnelle (en-tête entreprise, numéro, tableau des lignes, totaux, mentions légales, statut), en PDF et en feuille de style d'impression.

---

## 9. Paiements : simulation

Le paiement est **simulé**. Isole-le derrière une interface :

```python
class PasserelleDePaiement(Protocol):
    def initier(self, facture, montant, moyen) -> ResultatPaiement: ...
```
- Implémente `PasserelleSimulee` : espèces = acceptation immédiate ; Mobile Money et carte = petit écran de simulation (numéro de téléphone fictif ou carte fictive **non conservée**), délai court, issue **acceptée** ou **refusée** (option de forçage de l'échec pour la démonstration), génération d'une référence de transaction crédible.
- Le reste du code (enregistrement du paiement, reçu, passage à `PAYEE`, sortie de stock, crédit) ne dépend que de l'interface : un vrai prestataire pourra la remplacer sans toucher au métier. Documente ce point d'extension.
- Un échec de paiement n'enregistre aucun paiement et ne modifie ni la facture ni le stock.
- Bandeau discret « Mode simulation » visible sur les écrans de paiement.

---

## 10. Rapports et indicateurs (FS-26 à FS-28)

- Rapport de ventes (par période, par vendeur, par client, par produit), rapport de stock (état, valorisation, mouvements, produits sous seuil), produits les plus vendus par mois, créances à crédit, synthèse de caisse.
- Graphiques lisibles (barres, lignes) avec axes et unités ; export **CSV** et **PDF**.
- Le profil Vente ne voit **que ses propres chiffres** ; les indicateurs globaux sont réservés au Responsable.
- Les requêtes d'agrégation sont optimisées et testées sur un jeu de données volumineux (≥ 10 000 lignes de facture).

---

## 11. Données de démonstration

Commande `python manage.py seed_demo` (idempotente) créant une trentaine de produits réalistes (ciment, fer à béton de plusieurs diamètres, carrelage, sable, gravier, tôles, peinture…) répartis en catégories, des clients (particuliers et appels d'offres), des fournisseurs et des documents à plusieurs stades des circuits. **Décision utilisateur : ne créer aucun compte de démonstration et ne modifier aucun compte existant.** La commande nécessite un compte Vente et un Responsable existants et est désactivée hors développement.

---

## 12. Tests et qualité

- Les **scénarios de recette du cahier (section 11.2)** sont automatisés en tests d'intégration de bout en bout, un test par ligne du tableau.
- **Test paramétré de la matrice des droits** : pour chaque profil et chaque URL, résultat attendu (200, 302, 403, 404), y compris l'accès à l'objet d'un autre utilisateur.
- Tests des règles RG-01 à RG-12 (au moins un test positif et un négatif chacune), des machines à états (transitions interdites), de la concurrence sur le stock, de l'idempotence des paiements, du verrouillage après arrêt de caisse, de l'intégrité de la chaîne d'audit.
- Tests de sécurité : en-têtes de sécurité présents, CSRF, IDOR, injection, énumération d'utilisateurs, verrouillage par `axes`, expiration de session.
- Couverture ≥ **85 %** sur `services`, `selectors` et `permissions`. `ruff` propre, `bandit` propre, `manage.py check --deploy` propre.
- Intégration continue (GitHub Actions) : lint, tests, `pip-audit`, `bandit`, `check --deploy`.

---

## 13. Livrables (cahier 11.1)

1. Application fonctionnelle, lançable en une commande (`make run` ou `docker compose up`).
2. Code source et déploiement : `Dockerfile`, `docker-compose.yml`, `.env.example`, guide de déploiement (HTTPS, reverse proxy, sauvegarde planifiée).
3. `docs/GUIDE_UTILISATEUR.md` : un chapitre par profil, avec les parcours pas à pas.
4. `docs/DOCUMENTATION_TECHNIQUE.md` : architecture, modèle de données (schéma), machines à états, matrice des droits, mesures de sécurité, procédure de sauvegarde et restauration, point d'extension de la passerelle de paiement.
5. `docs/RAPPORT_DE_TESTS.md` : résultats de la recette par scénario, couverture, résultats des contrôles de sécurité.
6. `docs/HYPOTHESES.md` : toutes les hypothèses prises et les points du cahier restant à confirmer (section 10 du cahier), avec le paramètre correspondant.
7. `README.md` clair, `AGENTS.md` à jour.

---

## 14. Méthode de travail et plan par phases

Travaille **par phases**. À la fin de chaque phase : tests verts, lint propre, commit avec un message clair (Conventional Commits), et un court résumé de ce qui est fait, des hypothèses prises et de la suite. Ne passe pas à la phase suivante si la précédente est cassée.

1. **Fondations** : projet, configuration (dev/prod), Docker, PostgreSQL, CI, design system (tokens, layout, composants de base), page de connexion.
2. **Comptes et sécurité** : utilisateurs, profils, Argon2, `axes`, 2FA, sessions, matrice des droits centralisée, journal d'audit chaîné, gestion des comptes.
3. **Stock** : catégories, produits, mouvements, état du stock, inventaires.
4. **Clients, ventes** : clients, devis, pro forma, factures, remises, écran de création de facture, soumission.
5. **Validations** : file du Responsable, demandes d'opérations sensibles, règles RG-02, RG-03, RG-04, RG-10.
6. **Caisse** : passerelle simulée, encaissements, crédit, reçus PDF, mouvements, arrêt de caisse et verrouillage.
7. **Approvisionnement** : fournisseurs, commandes, réceptions et écarts.
8. **Rapports et tableaux de bord** par profil.
9. **Durcissement** : passe de sécurité complète (`check --deploy`, CSP, tests IDOR), accessibilité, performance (N+1), documents PDF.
10. **Finalisation** : données de démonstration, documentation, rapport de tests, relecture finale de conformité au cahier (tableau FS-01 à FS-28 et RG-01 à RG-12, chacun avec le fichier et le test qui le couvrent).

### Définition de « terminé »
- Toutes les fonctions de service FS-01 à FS-28 et toutes les règles RG-01 à RG-12 sont implémentées **et** couvertes par un test.
- Les 11 scénarios de recette passent.
- Aucune vue accessible sans contrôle de profil. Aucune règle métier uniquement côté client.
- `check --deploy`, `bandit`, `pip-audit`, `ruff` et les tests sont propres.
- L'application se lance depuis zéro avec les données de démonstration et chaque profil peut dérouler son parcours complet sans erreur.

### Style de code
Code typé (annotations), fonctions courtes, noms explicites, docstrings sur les services, pas de code mort, pas de `TODO` laissé sans entrée dans `docs/HYPOTHESES.md`. Chaque règle métier porte en commentaire la référence du cahier (ex. `# RG-04`).

---

Commence par lire `docs/cahier_des_charges.md` en entier, puis crée `AGENTS.md` et `docs/HYPOTHESES.md`, puis exécute la **phase 1**.
