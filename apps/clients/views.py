from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render

from apps.comptes.models import Profil
from apps.core.permissions import profils_requis

from .forms import ClientForm
from .models import Client


@profils_requis(Profil.VENTE, Profil.RESPONSABLE)
def liste_clients(request):
    page_obj = Paginator(Client.objects.all(), 25).get_page(request.GET.get("page"))
    return render(request, "clients/liste.html", {"clients": page_obj, "page_obj": page_obj})


@profils_requis(Profil.VENTE)
def creer_client(request):
    form = ClientForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        client = form.save()
        messages.success(request, "Client créé.")
        return redirect("detail_client", client_id=client.pk)
    return render(request, "clients/formulaire.html", {"form": form})


@profils_requis(Profil.VENTE, Profil.RESPONSABLE)
def detail_client(request, client_id):
    from django.shortcuts import get_object_or_404

    from apps.ventes.models import Facture

    client = get_object_or_404(Client, pk=client_id)
    factures = Facture.objects.filter(client=client).select_related("createur")
    if request.user.profil == Profil.VENTE:
        factures = factures.filter(createur=request.user)
    return render(request, "clients/detail.html", {"client": client, "factures": factures})
