from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from apps.comptes import views as comptes_views
from apps.core import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("connexion/", comptes_views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="deconnexion"),
    path("compte/mot-de-passe/", comptes_views.changer_mot_de_passe, name="changer_mot_de_passe"),
    path("compte/2fa/configurer/", comptes_views.configurer_2fa, name="configurer_2fa"),
    path("compte/2fa/verifier/", comptes_views.verifier_2fa, name="verifier_2fa"),
    path("gestion/comptes/", comptes_views.liste_comptes, name="liste_comptes"),
    path("gestion/comptes/creer/", comptes_views.creer_compte, name="creer_compte"),
    path("gestion/comptes/<int:utilisateur_id>/reinitialiser/", comptes_views.reinitialiser_mot_de_passe, name="reinitialiser_mot_de_passe"),
    path("gestion/comptes/<int:utilisateur_id>/statut/", comptes_views.changer_statut_compte, name="changer_statut_compte"),
    path("gestion/2fa/qr/", comptes_views.qr_2fa, name="qr_2fa"),
    path("", views.accueil, name="accueil"),
]
