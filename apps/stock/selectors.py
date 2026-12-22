"""Lectures optimisées du catalogue et des inventaires."""

from django.db.models import F

from apps.comptes.models import Profil

from .models import Inventaire, MouvementStock, Produit


def produits_visibles(utilisateur):
    produits = Produit.objects.select_related("categorie")
    if utilisateur.profil in {Profil.VENTE, Profil.CAISSE}:
        produits = produits.filter(actif=True)
    return produits


def inventaires_visibles():
    return Inventaire.objects.select_related("createur", "validateur").prefetch_related("lignes__produit")


def mouvements_visibles():
    return MouvementStock.objects.select_related("produit", "utilisateur", "produit__categorie")


def produits_en_alerte():
    return Produit.objects.filter(actif=True, quantite_stock__lte=F("seuil_alerte"))
