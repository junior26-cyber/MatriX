from django.shortcuts import render

from apps.comptes.models import Profil

from .dashboard import tableau_de_bord
from .permissions import profils_requis


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
def accueil(request):
    """Affiche l'espace de travail après authentification."""
    return render(request, "core/accueil.html", {"dashboard": tableau_de_bord(request.user)})
