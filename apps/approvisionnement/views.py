from decimal import InvalidOperation

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.comptes.models import Profil
from apps.core.audit_timeline import construire_timeline_audit
from apps.core.permissions import profils_requis

from .forms import CommandeForm, FournisseurForm, LigneCommandeForm
from .models import CommandeFournisseur, StatutCommande
from .services import (
    ErreurApprovisionnement,
    ajouter_ligne_commande,
    creer_commande,
    creer_fournisseur,
    creer_reception,
    soumettre_commande,
)


@profils_requis(Profil.STOCK, Profil.RESPONSABLE)
def liste_commandes(request):
    commandes = CommandeFournisseur.objects.select_related("fournisseur", "createur").prefetch_related(
        "lignes"
    )
    page_obj = Paginator(commandes, 25).get_page(request.GET.get("page"))
    return render(request, "approvisionnement/liste.html", {"commandes": page_obj, "page_obj": page_obj})


@profils_requis(Profil.STOCK)
def creer_fournisseur_view(request):
    form = FournisseurForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            creer_fournisseur(utilisateur=request.user, **form.cleaned_data)
        except ErreurApprovisionnement as erreur:
            form.add_error(None, str(erreur))
        else:
            messages.success(request, "Fournisseur enregistré.")
            return redirect("liste_commandes")
    return render(
        request, "approvisionnement/formulaire.html", {"form": form, "titre": "Nouveau fournisseur"}
    )


@profils_requis(Profil.STOCK)
def creer_commande_view(request):
    form = CommandeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        commande = creer_commande(fournisseur=form.cleaned_data["fournisseur"], utilisateur=request.user)
        return redirect("detail_commande", commande_id=commande.pk)
    return render(request, "approvisionnement/formulaire.html", {"form": form, "titre": "Nouvelle commande"})


@profils_requis(Profil.STOCK, Profil.RESPONSABLE)
def detail_commande(request, commande_id):
    commande = get_object_or_404(
        CommandeFournisseur.objects.select_related("fournisseur").prefetch_related("lignes__produit"),
        pk=commande_id,
    )
    editable = (
        request.user.profil == Profil.STOCK
        and commande.createur_id == request.user.pk
        and commande.statut == StatutCommande.BROUILLON
    )
    form = LigneCommandeForm(request.POST or None)
    if editable and request.method == "POST":
        if request.POST.get("action") == "ligne" and form.is_valid():
            try:
                ajouter_ligne_commande(commande_id=commande.pk, **form.cleaned_data)
            except ErreurApprovisionnement as erreur:
                messages.error(request, str(erreur))
        elif request.POST.get("action") == "soumettre":
            try:
                soumettre_commande(commande_id=commande.pk, utilisateur=request.user)
            except ErreurApprovisionnement as erreur:
                messages.error(request, str(erreur))
            else:
                messages.success(request, "Commande envoyée au Responsable.")
        return redirect("detail_commande", commande_id=commande.pk)
    reception_ids = [str(pk) for pk in commande.receptions.values_list("pk", flat=True)]
    timeline_audit = construire_timeline_audit(
        type_objet="CommandeFournisseur",
        objet_id=commande.pk,
        extra_ids=reception_ids,
    )
    return render(
        request,
        "approvisionnement/detail.html",
        {
            "commande": commande,
            "editable": editable,
            "form": form,
            "timeline_audit": timeline_audit,
        },
    )


@profils_requis(Profil.STOCK)
@require_POST
def receptionner(request, commande_id):
    commande = get_object_or_404(CommandeFournisseur, pk=commande_id, statut=StatutCommande.VALIDEE)
    quantites = {
        str(ligne.pk): request.POST.get(f"quantite_{ligne.pk}", "0") for ligne in commande.lignes.all()
    }
    try:
        creer_reception(
            commande_id=commande.pk,
            quantites=quantites,
            utilisateur=request.user,
            motif_ecart=request.POST.get("motif_ecart", ""),
        )
    except (ErreurApprovisionnement, ValueError, InvalidOperation) as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(
            request, "Réception saisie; son effet sur le stock attend la validation du Responsable."
        )
    return redirect("detail_commande", commande_id=commande.pk)
