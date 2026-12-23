from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.comptes.models import Profil
from apps.core.audit_timeline import construire_timeline_audit
from apps.core.authenticity import (
    calculer_signature_document,
    formater_code_controle,
    url_verification,
)
from apps.core.permissions import profils_requis

from .forms import DocumentForm, LigneForm, RemiseForm
from .models import StatutFacture, TypeDocument
from .selectors import factures_visibles
from .services import (
    ErreurVente,
    ajouter_ligne,
    appliquer_remise,
    creer_document,
    demander_annulation,
    soumettre_document,
)


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
def liste_factures(request):
    page_obj = Paginator(factures_visibles(request.user), 25).get_page(request.GET.get("page"))
    return render(request, "ventes/liste.html", {"factures": page_obj, "page_obj": page_obj})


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
    peut_annuler = (
        request.user.profil == Profil.VENTE
        and facture.createur_id == request.user.pk
        and facture.type_document == TypeDocument.FACTURE
        and facture.statut
        in {
            StatutFacture.VALIDEE,
            StatutFacture.PAYEE,
            StatutFacture.A_CREDIT,
            StatutFacture.SOLDEE,
        }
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
            elif action == "soumettre_credit":
                soumettre_document(facture_id=facture.pk, utilisateur=request.user, demander_credit=True)
                messages.success(request, "Demande de vente à crédit envoyée au Responsable.")
            elif action == "remise" and remise_form.is_valid():
                appliquee = appliquer_remise(
                    facture_id=facture.pk,
                    utilisateur=request.user,
                    type_remise=remise_form.cleaned_data["type_remise"],
                    remise=remise_form.cleaned_data["remise"],
                )
                if not appliquee:
                    messages.info(request, "Demande de remise envoyée au Responsable.")
                messages.success(request, "Remise appliquée.")
        except ErreurVente as erreur:
            messages.error(request, str(erreur))
        return redirect("detail_facture", facture_id=facture.pk)
    facture.refresh_from_db()
    timeline_audit = construire_timeline_audit(type_objet="Facture", objet_id=facture.pk)
    signature_auth = calculer_signature_document("facture", facture)
    return render(
        request,
        "ventes/detail.html",
        {
            "facture": facture,
            "editable": editable,
            "peut_annuler": peut_annuler,
            "ligne_form": ligne_form,
            "remise_form": remise_form,
            "timeline_audit": timeline_audit,
            "code_controle": formater_code_controle(signature_auth),
            "verification_url": url_verification(request, "facture", facture),
        },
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


@profils_requis(Profil.VENTE)
@require_POST
def annuler_facture(request, facture_id):
    facture = get_object_or_404(factures_visibles(request.user), pk=facture_id)
    try:
        demander_annulation(
            facture_id=facture.pk, utilisateur=request.user, motif=request.POST.get("motif", "")
        )
    except ErreurVente as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(request, "Demande d'annulation envoyée au Responsable.")
    return redirect("detail_facture", facture_id=facture.pk)
