from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.comptes.models import Profil
from apps.core.permissions import profils_requis
from apps.ventes.models import Facture, StatutFacture

from .forms import DepenseForm, PaiementForm
from .models import ArretCaisse, MouvementCaisse, Paiement
from .services import ErreurCaisse, arreter_caisse, encaisser, enregistrer_depense


@profils_requis(Profil.CAISSE, Profil.RESPONSABLE)
def tableau_caisse(request):
    factures = Facture.objects.filter(
        type_document="FACTURE", statut__in=[StatutFacture.VALIDEE, StatutFacture.A_CREDIT]
    ).select_related("client")
    paiements = Paiement.objects.select_related("facture", "caissier")[:50]
    mouvements = MouvementCaisse.objects.select_related("utilisateur")[:50]
    arrets = ArretCaisse.objects.select_related("caissier")[:20]
    factures_page = Paginator(factures, 25).get_page(request.GET.get("page"))
    return render(
        request,
        "caisse/tableau.html",
        {
            "factures": factures_page,
            "page_obj": factures_page,
            "paiements": paiements,
            "mouvements": mouvements,
            "arrets": arrets,
            "form_depense": DepenseForm(),
        },
    )


@profils_requis(Profil.CAISSE)
def payer_facture(request, facture_id):
    facture = get_object_or_404(Facture, pk=facture_id, type_document="FACTURE")
    form = PaiementForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            paiement = encaisser(facture_id=facture.pk, caissier=request.user, **form.cleaned_data)
        except ErreurCaisse as erreur:
            messages.error(request, str(erreur))
        else:
            messages.success(request, "Paiement enregistré et reçu généré.")
            return redirect("detail_recu", paiement_id=paiement.pk)
    return render(request, "caisse/paiement.html", {"facture": facture, "form": form})


@profils_requis(Profil.CAISSE, Profil.RESPONSABLE)
def detail_recu(request, paiement_id):
    paiement = get_object_or_404(
        Paiement.objects.select_related("facture__client", "caissier"), pk=paiement_id
    )
    return render(request, "caisse/recu.html", {"paiement": paiement})


@profils_requis(Profil.CAISSE)
@require_POST
def depense(request):
    form = DepenseForm(request.POST)
    if form.is_valid():
        try:
            enregistrer_depense(utilisateur=request.user, **form.cleaned_data)
        except ErreurCaisse as erreur:
            messages.error(request, str(erreur))
        else:
            messages.success(request, "Dépense enregistrée.")
    else:
        messages.error(request, "Vérifiez le montant et le motif.")
    return redirect("tableau_caisse")


@profils_requis(Profil.CAISSE)
@require_POST
def arret(request):
    try:
        arreter_caisse(utilisateur=request.user)
    except (ErreurCaisse, IntegrityError) as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(request, "Arrêt de caisse effectué; les opérations du jour sont verrouillées.")
    return redirect("tableau_caisse")
