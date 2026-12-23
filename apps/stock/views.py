"""Vues minces du stock : autorisations déclarées et services d'écriture dédiés."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.comptes.models import Profil
from apps.core.audit_timeline import construire_timeline_audit
from apps.core.permissions import profils_requis

from .forms import CategorieForm, ComptageForm, ProduitForm
from .models import Inventaire, Produit
from .selectors import inventaires_visibles, mouvements_visibles, produits_visibles
from .services import (
    ErreurStock,
    identifier_ecarts,
)
from .services import creer_categorie as service_creer_categorie
from .services import creer_inventaire as service_creer_inventaire
from .services import creer_produit as service_creer_produit
from .services import enregistrer_comptage as service_enregistrer_comptage
from .services import modifier_produit as service_modifier_produit


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
def liste_produits(request):
    page_obj = Paginator(produits_visibles(request.user), 25).get_page(request.GET.get("page"))
    return render(request, "stock/produits.html", {"produits": page_obj, "page_obj": page_obj})


@profils_requis(Profil.STOCK)
def creer_categorie(request):
    form = CategorieForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            service_creer_categorie(form.cleaned_data["libelle"], request.user)
        except ErreurStock as erreur:
            form.add_error("libelle", str(erreur))
        else:
            messages.success(request, "Catégorie créée.")
            return redirect("creer_produit")
    return render(
        request,
        "stock/formulaire.html",
        {"form": form, "titre": "Créer une catégorie", "retour": "liste_produits"},
    )


@profils_requis(Profil.STOCK)
def creer_produit(request):
    form = ProduitForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            service_creer_produit(utilisateur=request.user, **form.cleaned_data)
        except ErreurStock as erreur:
            form.add_error(None, str(erreur))
        else:
            messages.success(
                request, "Produit créé. Le stock démarre à zéro et sera modifié par des mouvements validés."
            )
            return redirect("liste_produits")
    return render(
        request,
        "stock/formulaire.html",
        {"form": form, "titre": "Créer un produit", "retour": "liste_produits"},
    )


@profils_requis(Profil.STOCK)
def modifier_produit(request, produit_id):
    produit = get_object_or_404(Produit, pk=produit_id)
    form = ProduitForm(request.POST or None, instance=produit)
    if request.method == "POST" and form.is_valid():
        try:
            service_modifier_produit(produit=produit, utilisateur=request.user, **form.cleaned_data)
        except ErreurStock as erreur:
            form.add_error(None, str(erreur))
        else:
            messages.success(request, "Produit modifié. La quantité en stock n'a pas été changée.")
            return redirect("liste_produits")
    return render(
        request,
        "stock/formulaire.html",
        {"form": form, "titre": "Modifier un produit", "retour": "liste_produits"},
    )


@profils_requis(Profil.STOCK, Profil.RESPONSABLE)
def liste_inventaires(request):
    page_obj = Paginator(inventaires_visibles(), 25).get_page(request.GET.get("page"))
    return render(request, "stock/inventaires.html", {"inventaires": page_obj, "page_obj": page_obj})


@profils_requis(Profil.STOCK)
def creer_inventaire(request):
    if request.method == "POST":
        inventaire = service_creer_inventaire(utilisateur=request.user)
        messages.success(request, "Inventaire créé. Comptez tous les produits actifs avant de le soumettre.")
        return redirect("detail_inventaire", inventaire_id=inventaire.pk)
    return render(request, "stock/confirmer_inventaire.html")


@profils_requis(Profil.STOCK, Profil.RESPONSABLE)
def detail_inventaire(request, inventaire_id):
    inventaire = get_object_or_404(inventaires_visibles(), pk=inventaire_id)
    form = ComptageForm(inventaire=inventaire)
    timeline_audit = construire_timeline_audit(type_objet="Inventaire", objet_id=inventaire.pk)
    return render(
        request,
        "stock/inventaire_detail.html",
        {"inventaire": inventaire, "form": form, "timeline_audit": timeline_audit},
    )


@profils_requis(Profil.STOCK)
@require_POST
def enregistrer_comptage(request, inventaire_id):
    inventaire = get_object_or_404(Inventaire, pk=inventaire_id)
    form = ComptageForm(request.POST, inventaire=inventaire)
    if form.is_valid():
        try:
            service_enregistrer_comptage(
                inventaire_id=inventaire.pk,
                produit_id=form.cleaned_data["ligne"].produit_id,
                quantite_comptee=form.cleaned_data["quantite_comptee"],
                utilisateur=request.user,
            )
        except ErreurStock as erreur:
            messages.error(request, str(erreur))
        else:
            messages.success(request, "Comptage enregistré.")
    else:
        messages.error(request, "Vérifiez le produit et la quantité comptée.")
    return redirect("detail_inventaire", inventaire_id=inventaire.pk)


@profils_requis(Profil.STOCK)
@require_POST
def soumettre_inventaire(request, inventaire_id):
    inventaire = get_object_or_404(Inventaire, pk=inventaire_id)
    try:
        with transaction.atomic():
            identifier_ecarts(inventaire_id=inventaire.pk, utilisateur=request.user)
            from apps.validations.models import TypeDemande
            from apps.validations.services import creer_demande

            creer_demande(type_demande=TypeDemande.INVENTAIRE, objet_id=inventaire.pk, demandeur=request.user)
    except ErreurStock as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(request, "Écarts calculés. Le Responsable doit valider avant tout ajustement.")
    return redirect("detail_inventaire", inventaire_id=inventaire.pk)


@profils_requis(Profil.STOCK, Profil.RESPONSABLE)
def liste_mouvements(request):
    page_obj = Paginator(mouvements_visibles(), 50).get_page(request.GET.get("page"))
    return render(request, "stock/mouvements.html", {"mouvements": page_obj, "page_obj": page_obj})
