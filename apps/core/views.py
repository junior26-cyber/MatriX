from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def accueil(request):
    """Affiche la première page authentifiée de l'application."""
    return render(request, "core/accueil.html")
