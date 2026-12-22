from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.comptes.models import Profil
from apps.core.permissions import profils_requis

from .forms import DocumentForm, LigneForm, RemiseForm
from .models import StatutFacture, TypeDocument
from .selectors import factures_visibles
from .services import ErreurVente, ajouter_ligne, creer_document, soumettre_document


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
def liste_factures(request):
    return render(request, "ventes/liste.html", {"factures": factures_visibles(request.user)})


@profils_requis(Profil.VENTE)
def creer_document_view(request, client_id=None):
    initial = {"client": client_id} if client_id else None
    form = DocumentForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        facture = creer_document(
            client=form.cleaned_data["client"],
            utilisateur=request.user,
            type_document=form.cleaned_data["type_document"],
        )
        return redirect("detail_facture", facture_id=facture.pk)
    return render(request, "ventes/document_form.html", {"form": form})


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
def detail_facture(request, facture_id):
    facture = get_object_or_404(factures_visibles(request.user), pk=facture_id)
    editable = (
        request.user.profil == Profil.VENTE
        and facture.createur_id == request.user.pk
        and facture.statut == StatutFacture.BROUILLON
    )
    ligne_form = LigneForm(request.POST or None)
    remise_form = RemiseForm(request.POST or None)
    if editable and request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "ligne" and ligne_form.is_valid():
                ajouter_ligne(
                    facture_id=facture.pk,
                    produit_id=ligne_form.cleaned_data["produit"].pk,
                    quantite=ligne_form.cleaned_data["quantite"],
                    utilisateur=request.user,
                )
                messages.success(request, "Ligne ajoutée au brouillon.")
            elif action == "soumettre":
                soumettre_document(facture_id=facture.pk, utilisateur=request.user)
                messages.success(request, "Document soumis.")
            elif action == "remise" and remise_form.is_valid():
                facture.type_remise = remise_form.cleaned_data["type_remise"]
                facture.remise = remise_form.cleaned_data["remise"]
                from .services import _recalculer

                _recalculer(facture)
                facture.save(update_fields=["type_remise", "remise"])
                messages.success(request, "Remise appliquée.")
        except ErreurVente as erreur:
            messages.error(request, str(erreur))
        return redirect("detail_facture", facture_id=facture.pk)
    facture.refresh_from_db()
    return render(
        request,
        "ventes/detail.html",
        {"facture": facture, "editable": editable, "ligne_form": ligne_form, "remise_form": remise_form},
    )


@profils_requis(Profil.VENTE)
@require_POST
def convertir_document(request, facture_id, type_document):
    source = get_object_or_404(factures_visibles(request.user), pk=facture_id)
    if source.statut not in {StatutFacture.VALIDEE, StatutFacture.REJETEE} or type_document not in {
        TypeDocument.DEVIS,
        TypeDocument.PRO_FORMA,
        TypeDocument.FACTURE,
    }:
        messages.error(request, "Cette conversion n'est pas autorisée.")
        return redirect("detail_facture", facture_id=source.pk)
    cible = creer_document(
        client=source.client, utilisateur=request.user, type_document=type_document, source=source
    )
    return redirect("detail_facture", facture_id=cible.pk)
