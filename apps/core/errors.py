from django.shortcuts import render


def permission_refusee(request, exception=None):
    return render(request, "403.html", status=403)


def page_introuvable(request, exception=None):
    return render(request, "404.html", status=404)


def erreur_serveur(request):
    return render(request, "500.html", status=500)
