from apps.comptes.models import Profil
from apps.validations.models import DemandeValidation


def navigation_context(request):
    """Expose uniquement le compteur requis par le menu du Responsable."""
    pending = 0
    user = getattr(request, "user", None)
    if user and user.is_authenticated and (user.is_superuser or user.profil == Profil.RESPONSABLE):
        pending = DemandeValidation.objects.filter(statut="EN_ATTENTE").count()
    return {"navigation": {"validations_en_attente": pending}}
