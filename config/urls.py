from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from apps.approvisionnement import views as approvisionnement_views
from apps.caisse import views as caisse_views
from apps.clients import views as clients_views
from apps.comptes import views as comptes_views
from apps.core import chart_views, errors, report_views, search_views, verification_views, views
from apps.stock import views as stock_views
from apps.validations import views as validations_views
from apps.ventes import views as ventes_views

admin.site.site_header = "MatriX · Administration technique"
admin.site.site_title = "MatriX"
admin.site.index_title = "Administration système"

urlpatterns = [
    path("matrix-admin-interne-7f3c/", admin.site.urls),
    path("connexion/", comptes_views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="deconnexion"),
    path("compte/mot-de-passe/", comptes_views.changer_mot_de_passe, name="changer_mot_de_passe"),
    path("compte/2fa/configurer/", comptes_views.configurer_2fa, name="configurer_2fa"),
    path("compte/2fa/verifier/", comptes_views.verifier_2fa, name="verifier_2fa"),
    path("gestion/comptes/", comptes_views.liste_comptes, name="liste_comptes"),
    path("gestion/comptes/creer/", comptes_views.creer_compte, name="creer_compte"),
    path(
        "gestion/comptes/<int:utilisateur_id>/reinitialiser/",
        comptes_views.reinitialiser_mot_de_passe,
        name="reinitialiser_mot_de_passe",
    ),
    path(
        "gestion/comptes/<int:utilisateur_id>/statut/",
        comptes_views.changer_statut_compte,
        name="changer_statut_compte",
    ),
    path("stock/produits/", stock_views.liste_produits, name="liste_produits"),
    path("stock/produits/creer/", stock_views.creer_produit, name="creer_produit"),
    path("stock/categories/creer/", stock_views.creer_categorie, name="creer_categorie"),
    path("stock/produits/<uuid:produit_id>/modifier/", stock_views.modifier_produit, name="modifier_produit"),
    path("stock/inventaires/", stock_views.liste_inventaires, name="liste_inventaires"),
    path("stock/inventaires/creer/", stock_views.creer_inventaire, name="creer_inventaire"),
    path("stock/inventaires/<uuid:inventaire_id>/", stock_views.detail_inventaire, name="detail_inventaire"),
    path(
        "stock/inventaires/<uuid:inventaire_id>/comptage/",
        stock_views.enregistrer_comptage,
        name="enregistrer_comptage",
    ),
    path(
        "stock/inventaires/<uuid:inventaire_id>/soumettre/",
        stock_views.soumettre_inventaire,
        name="soumettre_inventaire",
    ),
    path("stock/mouvements/", stock_views.liste_mouvements, name="liste_mouvements"),
    path("approvisionnement/", approvisionnement_views.liste_commandes, name="liste_commandes"),
    path(
        "approvisionnement/previsions/",
        approvisionnement_views.previsions_rupture,
        name="previsions_rupture",
    ),
    path(
        "approvisionnement/commandes/preparer-auto/",
        approvisionnement_views.preparer_commande_prevision,
        name="preparer_commande_prevision",
    ),
    path(
        "approvisionnement/fournisseurs/creer/",
        approvisionnement_views.creer_fournisseur_view,
        name="creer_fournisseur",
    ),
    path(
        "approvisionnement/commandes/creer/",
        approvisionnement_views.creer_commande_view,
        name="creer_commande",
    ),
    path(
        "approvisionnement/commandes/<uuid:commande_id>/",
        approvisionnement_views.detail_commande,
        name="detail_commande",
    ),
    path(
        "approvisionnement/commandes/<uuid:commande_id>/reception/",
        approvisionnement_views.receptionner,
        name="receptionner_commande",
    ),
    path("clients/", clients_views.liste_clients, name="liste_clients"),
    path("clients/creer/", clients_views.creer_client, name="creer_client"),
    path("clients/<uuid:client_id>/", clients_views.detail_client, name="detail_client"),
    path(
        "clients/<uuid:client_id>/documents/creer/",
        ventes_views.creer_document_view,
        name="creer_document_client",
    ),
    path("ventes/", ventes_views.liste_factures, name="liste_factures"),
    path("ventes/creer/", ventes_views.creer_document_view, name="creer_document"),
    path("ventes/<uuid:facture_id>/", ventes_views.detail_facture, name="detail_facture"),
    path(
        "ventes/<uuid:facture_id>/pdf/",
        verification_views.telecharger_facture_pdf,
        name="telecharger_facture_pdf",
    ),
    path("ventes/<uuid:facture_id>/annuler/", ventes_views.annuler_facture, name="annuler_facture"),
    path(
        "ventes/<uuid:facture_id>/convertir/<str:type_document>/",
        ventes_views.convertir_document,
        name="convertir_document",
    ),
    path("validations/", validations_views.file_validations, name="file_validations"),
    path("validations/<uuid:demande_id>/traiter/", validations_views.traiter_demande, name="traiter_demande"),
    path("caisse/", caisse_views.tableau_caisse, name="tableau_caisse"),
    path("caisse/factures/<uuid:facture_id>/payer/", caisse_views.payer_facture, name="payer_facture"),
    path("caisse/recus/<uuid:paiement_id>/", caisse_views.detail_recu, name="detail_recu"),
    path(
        "caisse/recus/<uuid:paiement_id>/pdf/",
        verification_views.telecharger_recu_pdf,
        name="telecharger_recu_pdf",
    ),
    path("caisse/depense/", caisse_views.depense, name="depense_caisse"),
    path("caisse/arret/", caisse_views.arret, name="arret_caisse"),
    path("rapports/<str:type_rapport>/", report_views.rapport, name="rapport"),
    path(
        "rapports/<str:type_rapport>/export.csv", report_views.export_rapport_csv, name="export_rapport_csv"
    ),
    path(
        "rapports/api/<str:type_rapport>/",
        chart_views.rapport_graphique_api,
        name="rapport_graphique_api",
    ),
    path(
        "tableau-de-bord/api/graphiques/", chart_views.dashboard_graphique_api, name="dashboard_graphique_api"
    ),
    path(
        "verifier/qr/<str:type_doc>/<uuid:doc_id>.svg",
        verification_views.qr_code_document_svg,
        name="qr_code_document_svg",
    ),
    path(
        "verifier/<str:type_doc>/<uuid:doc_id>/",
        verification_views.verifier_document,
        name="verifier_document",
    ),
    path("api/recherche/", search_views.recherche_api, name="recherche_api"),
    path("", views.accueil, name="accueil"),
]

handler403 = errors.permission_refusee
handler404 = errors.page_introuvable
handler500 = errors.erreur_serveur
