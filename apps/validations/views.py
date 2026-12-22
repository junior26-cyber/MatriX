from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.comptes.models import Profil
from apps.core.permissions import profils_requis

from .models import DemandeValidation
from .services import ErreurValidation, decider_demande


@profils_requis(Profil.RESPONSABLE)
def file_validations(request):
    demandes = DemandeValidation.objects.filter(statut="EN_ATTENTE").select_related("demandeur")
    page_obj = Paginator(demandes, 25).get_page(request.GET.get("page"))
    return render(request, "validations/liste.html", {"demandes": page_obj, "page_obj": page_obj})


@profils_requis(Profil.RESPONSABLE)
@require_POST
def traiter_demande(request, demande_id):
    demande = get_object_or_404(DemandeValidation, pk=demande_id)
    accepter = request.POST.get("decision") == "accepter"
    try:
        decider_demande(
            demande_id=demande.pk,
            decideur=request.user,
            accepter=accepter,
            motif=request.POST.get("motif", ""),
        )
    except ErreurValidation as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(request, "Décision enregistrée.")
    return redirect("file_validations")
