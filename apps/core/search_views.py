from django.core.cache import cache
from django.db.models import Q
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.approvisionnement.models import CommandeFournisseur
from apps.clients.models import Client
from apps.comptes.models import Profil
from apps.core.permissions import profils_requis
from apps.stock.models import Produit
from apps.ventes.models import Facture

LIMITE_RECHERCHE_PAR_MINUTE = 40


def _recherche_limitee(user_id):
    key = f"matrix:search:rate:{user_id}"
    if cache.add(key, 1, timeout=60):
        return True
    try:
        return cache.incr(key) <= LIMITE_RECHERCHE_PAR_MINUTE
    except ValueError:
        cache.set(key, 1, timeout=60)
        return True


def _resultat(titre, detail, url, categorie):
    return {"titre": titre, "detail": detail, "url": url, "categorie": categorie}


def _chercher(user, query):
    results = []
    produits = Produit.objects.filter(actif=True, designation__icontains=query).order_by("designation")[:5]
    results.extend(
        _resultat(
            p.designation,
            f"Stock · {p.quantite_stock} {p.get_unite_display()}",
            reverse("liste_produits"),
            "Produit",
        )
        for p in produits
    )

    factures = Facture.objects.select_related("client").filter(
        Q(numero__icontains=query) | Q(client__nom__icontains=query)
    )
    if user.profil == Profil.VENTE:
        factures = factures.filter(createur=user)
    factures = factures.order_by("-date_creation")[:6]
    results.extend(
        _resultat(
            facture.numero or "Brouillon",
            f"{facture.client.nom} · {facture.get_statut_display()}",
            reverse("detail_facture", kwargs={"facture_id": facture.pk}),
            "Vente",
        )
        for facture in factures
    )

    if user.profil in {Profil.VENTE, Profil.RESPONSABLE}:
        clients = Client.objects.filter(actif=True, nom__icontains=query).order_by("nom")[:5]
        results.extend(
            _resultat(
                client.nom,
                client.telephone or "Client",
                reverse("detail_client", kwargs={"client_id": client.pk}),
                "Client",
            )
            for client in clients
        )

    if user.profil in {Profil.STOCK, Profil.RESPONSABLE}:
        commandes = (
            CommandeFournisseur.objects.select_related("fournisseur")
            .filter(Q(numero__icontains=query) | Q(fournisseur__nom__icontains=query))
            .order_by("-date_creation")[:5]
        )
        results.extend(
            _resultat(
                commande.numero,
                f"{commande.fournisseur.nom} · {commande.get_statut_display()}",
                reverse("detail_commande", kwargs={"commande_id": commande.pk}),
                "Commande fournisseur",
            )
            for commande in commandes
        )
    return results[:20]


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
@require_GET
@never_cache
def recherche_api(request):
    query = request.GET.get("q", "").strip()
    if len(query) > 100:
        return JsonResponse({"erreur": "Recherche invalide."}, status=400)
    if not _recherche_limitee(request.user.pk):
        return JsonResponse({"erreur": "Trop de recherches. Réessayez bientôt."}, status=429)
    if len(query) < 2:
        return JsonResponse({"resultats": []})
    key = f"matrix:search:{request.user.profil}:{request.user.pk}:{query.casefold()}"
    results = cache.get(key)
    if results is None:
        results = _chercher(request.user, query)
        cache.set(key, results, timeout=30)
    return JsonResponse({"resultats": results})
