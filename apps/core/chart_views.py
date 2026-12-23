from datetime import date, timedelta

from django.core.cache import cache
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.comptes.models import Profil
from apps.core.permissions import profils_requis

from .chart_selectors import graphiques_tableau_de_bord
from .report_views import _donnees_graphique
from .reporting import rapport_caisse, rapport_stock, rapport_ventes

PERIODES_GRAPHIQUES = {
    "aujourdhui",
    "7jours",
    "30jours",
    "ce_mois",
    "mois_dernier",
    "12mois",
    "personnalisee",
}
TYPES_RAPPORT = {"ventes", "stock", "caisse"}
LIMITE_REQUETES_PAR_MINUTE = 30
DUREE_CACHE_SECONDES = 45


def _periode(request):
    aujourd_hui = timezone.localdate()
    periode = request.GET.get("periode", "30jours")
    if periode not in PERIODES_GRAPHIQUES:
        return None
    if periode == "aujourdhui":
        return aujourd_hui, aujourd_hui
    if periode == "7jours":
        return aujourd_hui - timedelta(days=6), aujourd_hui
    if periode == "30jours":
        return aujourd_hui - timedelta(days=29), aujourd_hui
    if periode == "ce_mois":
        return aujourd_hui.replace(day=1), aujourd_hui
    if periode == "mois_dernier":
        premier_jour = aujourd_hui.replace(day=1)
        fin = premier_jour - timedelta(days=1)
        return fin.replace(day=1), fin
    if periode == "12mois":
        mois = aujourd_hui.month - 11
        annee = aujourd_hui.year
        if mois <= 0:
            mois += 12
            annee -= 1
        return date(annee, mois, 1), aujourd_hui

    debut_text = request.GET.get("debut", "")
    fin_text = request.GET.get("fin", "")
    try:
        debut = date.fromisoformat(debut_text)
        fin = date.fromisoformat(fin_text)
    except ValueError:
        return None
    if debut > fin or (fin - debut).days > 366:
        return None
    if fin > aujourd_hui:
        return None
    return debut, fin


def _limite_requetes(user_id):
    cle = f"matrix:charts:rate:user:{user_id}"
    if cache.add(cle, 1, timeout=60):
        return True
    try:
        return cache.incr(cle) <= LIMITE_REQUETES_PAR_MINUTE
    except ValueError:
        cache.set(cle, 1, timeout=60)
        return True


def _payload_rapport(type_rapport, utilisateur, debut, fin):
    if type_rapport == "ventes":
        donnees = rapport_ventes(utilisateur, debut, fin)
    elif type_rapport == "stock":
        donnees = rapport_stock(debut, fin)
    else:
        donnees = rapport_caisse(debut, fin)
    graphique = _donnees_graphique(type_rapport, donnees)
    payload = {
        "titre": graphique["titre"],
        "format": graphique["format"],
        "labels": graphique["labels"],
        "valeurs": graphique["valeurs"],
        "type": graphique.get("type", "bar"),
        "debut": debut.isoformat(),
        "fin": fin.isoformat(),
    }
    if "orientation" in graphique:
        payload["orientation"] = graphique["orientation"]
    if "seuil_caisse" in graphique:
        payload["seuil_caisse"] = graphique["seuil_caisse"]
    return payload


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
@require_GET
@never_cache
def rapport_graphique_api(request, type_rapport):
    """Retourne une agrégation de rapport dans le même périmètre que sa page."""
    from django.core.exceptions import PermissionDenied
    from django.http import Http404

    if type_rapport not in TYPES_RAPPORT:
        raise Http404
    if not _limite_requetes(request.user.pk):
        return JsonResponse({"erreur": "Trop de demandes. Réessayez dans une minute."}, status=429)
    periode = _periode(request)
    if periode is None:
        return JsonResponse({"erreur": "Période invalide."}, status=400)
    debut, fin = periode
    if type_rapport == "ventes" and request.user.profil not in {Profil.VENTE, Profil.RESPONSABLE}:
        raise PermissionDenied
    if type_rapport == "stock" and request.user.profil not in {Profil.STOCK, Profil.RESPONSABLE}:
        raise PermissionDenied
    if type_rapport == "caisse" and request.user.profil not in {Profil.CAISSE, Profil.RESPONSABLE}:
        raise PermissionDenied

    cle_cache = (
        f"matrix:charts:report:{request.user.profil}:{request.user.pk}:"
        f"{type_rapport}:{debut.isoformat()}:{fin.isoformat()}"
    )
    payload = cache.get(cle_cache)
    if payload is None:
        payload = _payload_rapport(type_rapport, request.user, debut, fin)
        cache.set(cle_cache, payload, timeout=DUREE_CACHE_SECONDES)
    return JsonResponse(payload)


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
@require_GET
@never_cache
def dashboard_graphique_api(request):
    """Agrégations des graphiques de tableau de bord, isolées par profil et utilisateur."""
    if not _limite_requetes(request.user.pk):
        return JsonResponse({"erreur": "Trop de demandes. Réessayez dans une minute."}, status=429)
    periode = _periode(request)
    if periode is None:
        return JsonResponse({"erreur": "Période invalide."}, status=400)
    debut, fin = periode
    cle_cache = (
        f"matrix:charts:dashboard:{request.user.profil}:{request.user.pk}:"
        f"{debut.isoformat()}:{fin.isoformat()}"
    )
    graphiques = cache.get(cle_cache)
    if graphiques is None:
        graphiques = graphiques_tableau_de_bord(request.user, debut, fin)
        cache.set(cle_cache, graphiques, timeout=DUREE_CACHE_SECONDES)
    return JsonResponse({"debut": debut.isoformat(), "fin": fin.isoformat(), "graphiques": graphiques})
