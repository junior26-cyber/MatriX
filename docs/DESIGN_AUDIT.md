# Audit design MatriX

Audit de départ réalisé le 22 décembre 2026 avant la phase 1 de la refonte. Les 32 templates HTML, les feuilles CSS globales et les écrans principaux (connexion, tableaux de bord, listes, formulaires, validations, caisse, rapports et documents) ont été examinés.

## État observé

- Les pages métiers répètent les mêmes en-têtes et conteneurs, avec des variantes de navigation selon les templates. Les pages de formulaire et de détail sont parfois dépourvues d'en-tête.
- `app.css` accumulait plusieurs déclarations `:root` et des règles successives. `comptes.css` redéfinissait aussi tableaux, messages et formulaires.
- Les couleurs, tailles de texte, espacements et rayons n'étaient pas définis dans une source de tokens unique. Plusieurs couleurs étaient codées directement dans les composants.
- L'interface était uniquement claire. Il n'y avait ni thème sombre, ni préférence système, ni commande de bascule mémorisée.
- Les KPI sont des cartes simples; formulaires et tableaux utilisent souvent le rendu Django par défaut. Les états vides et les statuts ne sont pas homogènes.
- Le tableau de bord n'avait pas de graphiques. Le rapport avait reçu une visualisation SVG locale, mais pas de socle Chart.js partagé, de sélecteur de période interactif ou d'exports graphiques.
- La CSP autorise uniquement les scripts et styles de même origine. L'inventaire des templates ne révèle pas de script inline ni de dépendance externe; cette contrainte doit rester en place.
- La police Inter n'est pas encore auto-hébergée dans `static/`; le navigateur retombe sur Segoe UI/Arial selon la plateforme.
- Le menu mobile et quelques règles responsive existaient, mais aucune conversion générale des tableaux en cartes mobiles n'est en place.

## Priorités de correction

| Priorité | Constat | Traitement prévu |
|---|---|---|
| P0 | Établir une palette et des tokens cohérents avant de multiplier les composants | Phase 1 : `static/css/tokens.css`, thèmes clair/sombre et composants de base |
| P0 | Ajouter le mode sombre sans assouplir CSP ni ajouter de script inline | Phase 1 : variables CSS, préférence système, bascule locale mémorisée dans `static/js/app.js` |
| P1 | Réduire les écarts de structure et améliorer les parcours communs | Phase 2 : navigation, barre supérieure, recherche, validations et responsive |
| P1 | Remplacer les visualisations isolées par un socle de graphiques cohérent et autorisé par profil | Phase 3 puis phase 4 : Chart.js auto-hébergé, agrégations et tests des périmètres |
| P1 | Améliorer la densité et la lisibilité des formulaires, listes, validations et caisse | Phase 5 : composants et écrans prioritaires |
| P2 | Uniformiser les documents imprimables, erreurs et états vides | Phase 5 puis phase 6 |
| P2 | Héberger Inter, optimiser les fichiers statiques et ajouter des captures de référence | Phase 7 |

## Phases de design réalisées

- **Phase 1 :** source des tokens `static/css/tokens.css`, thème clair/sombre système et mémorisé, styles de base dans `static/css/theme.css`.
- **Phase 2 :** menu par profil, compteur de validations, palette Ctrl/Cmd+K, navigation clavier et recherche d'entités protégée.
- **Phase 3 :** endpoints de rapport et tableau de bord authentifiés, période validée, cache de 45 secondes et limite de 30 appels/minute. Vente reste limitée à ses propres factures.
- **Phase 4 :** graphiques pour Vente, Stock, Caisse et Responsable; période, rafraîchissement toutes les 60 secondes, états chargement/erreur/vide, export CSV/PNG et tableau de données.
- **Phase 5 :** listes filtrables/triables et cartes mobiles; écrans validation, facturation, paiement et reçu, connexion, erreurs et progression de facture retravaillés.
- **Phase 6 :** rapports dynamiques ventes/stock/caisse, période sans rechargement du graphique, variantes SVG barres/ligne/anneau et impression navigateur.
- **Phase 7 :** tests d'accès, confidentialité, CSP, débit/requêtes, vérifications Ruff/Bandit et documentation actualisée.
- Aucun modèle, migration, droit métier ou flux transactionnel n'a été modifié pour la refonte.

## Limites restant visibles

- Les graphiques actuels sont rendus en SVG local. Chart.js 4.6.3 est demandé par le prompt, mais npm/GitHub sont inaccessibles depuis cet environnement et la récupération a expiré. Aucun CDN n'a été ajouté. Le rendu SVG assure les graphiques dynamiques, mais son remplacement par Chart.js reste à faire.
- Les rapports et reçus s'impriment avec leurs graphiques SVG et proposent les exports CSV/PNG. La génération PDF côté serveur reste à faire, car WeasyPrint n'est pas installé.
- Le tri et le filtre agissent sur les lignes de la page déjà paginée. Les graphiques n'ont pas encore la comparaison à la période précédente ni l'exploration par clic vers un résultat filtré.
- La police Inter variable auto-hébergée reste absente; le repli système est utilisé. Aucune capture navigateur ni mesure Lighthouse n'a pu être produite ici.

## Vérifications finales

- Suite Django de référence avant la refonte : 24 tests réussis.
- Suite Django finale : 37 tests réussis (13 sécurité, 11 recette, 13 graphiques/recherche).
- CSP inchangée (`script-src 'self'`, `style-src 'self'`); scripts auto-hébergés, aucun CDN ni JavaScript inline.
- `ruff`, format Ruff, Bandit, `check --deploy`, contrôle des migrations et chargement des 36 templates passent. La relance pip-audit ne peut pas joindre PyPI.
