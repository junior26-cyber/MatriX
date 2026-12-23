from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from apps.caisse.models import ArretCaisse, MouvementCaisse
from apps.comptes.models import Profil
from apps.validations.models import DemandeValidation

CASH_MIN_FLOAT = 200_000


def navigation_context(request):
    """Expose le compteur de validations et les repères visuels lecture seule de la topbar."""
    pending = 0
    caisse_ui = None
    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        if user.is_superuser or user.profil == Profil.RESPONSABLE:
            pending = DemandeValidation.objects.filter(statut="EN_ATTENTE").count()
        if user.is_superuser or user.profil in {Profil.CAISSE, Profil.RESPONSABLE}:
            aujourd_hui = timezone.localdate()
            arret = ArretCaisse.objects.filter(jour=aujourd_hui).first()
            recettes_jour = (
                MouvementCaisse.objects.filter(
                    date_heure__date=aujourd_hui, type_mouvement=MouvementCaisse.Type.RECETTE
                ).aggregate(total=Sum("montant"))["total"]
                or Decimal(0)
            )
            depenses_jour = (
                MouvementCaisse.objects.filter(
                    date_heure__date=aujourd_hui, type_mouvement=MouvementCaisse.Type.DEPENSE
                ).aggregate(total=Sum("montant"))["total"]
                or Decimal(0)
            )
            solde_jour = recettes_jour - depenses_jour
            seuil = Decimal(CASH_MIN_FLOAT)
            ecart = max(seuil - solde_jour, Decimal(0))
            caisse_ui = {
                "cash_min_float": CASH_MIN_FLOAT,
                "solde_jour": solde_jour,
                "recettes_jour": recettes_jour,
                "depenses_jour": depenses_jour,
                "ecart_seuil": ecart,
                "sous_seuil": solde_jour < seuil,
                "critique": solde_jour < (seuil / 2),
                "caisse_arretee": arret is not None,
                "arret_du_jour": arret,
            }
    return {
        "navigation": {"validations_en_attente": pending},
        "caisse_ui": caisse_ui,
        "CASH_MIN_FLOAT": CASH_MIN_FLOAT,
    }
