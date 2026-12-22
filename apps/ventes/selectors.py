from apps.comptes.models import Profil

from .models import Facture


def factures_visibles(utilisateur):
    factures = Facture.objects.select_related("client", "createur").prefetch_related("lignes__produit")
    if utilisateur.profil == Profil.VENTE:
        factures = factures.filter(createur=utilisateur)
    return factures
