from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def accueil(request):
    """Affiche l'espace de travail après authentification."""
    return render(request, "core/accueil.html")
