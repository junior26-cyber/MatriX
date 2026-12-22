"""Contrôles d'accès déclaratifs partagés par les vues."""

import logging
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError

from apps.comptes.models import Profil

logger = logging.getLogger("security.permissions")

MATRICE_DROITS = {
    "factures": {
        Profil.VENTE: frozenset({"gerer_propres"}),
        Profil.STOCK: frozenset({"lecture"}),
        Profil.CAISSE: frozenset({"lecture"}),
        Profil.RESPONSABLE: frozenset({"lecture"}),
    },
    "approvisionnement": {
        Profil.VENTE: frozenset({"lecture"}),
        Profil.STOCK: frozenset({"gerer"}),
        Profil.CAISSE: frozenset(),
        Profil.RESPONSABLE: frozenset({"lecture"}),
    },
    "caisse": {
        Profil.VENTE: frozenset(),
        Profil.STOCK: frozenset(),
        Profil.CAISSE: frozenset({"gerer"}),
        Profil.RESPONSABLE: frozenset({"lecture"}),
    },
    "stock": {
        Profil.VENTE: frozenset({"lecture"}),
        Profil.STOCK: frozenset({"gerer"}),
        Profil.CAISSE: frozenset({"lecture"}),
        Profil.RESPONSABLE: frozenset({"lecture"}),
    },
    "validation": {
        Profil.VENTE: frozenset(),
        Profil.STOCK: frozenset(),
        Profil.CAISSE: frozenset(),
        Profil.RESPONSABLE: frozenset({"valider"}),
    },
    "rapports": {
        Profil.VENTE: frozenset({"ventes_propres"}),
        Profil.STOCK: frozenset({"stock"}),
        Profil.CAISSE: frozenset({"caisse"}),
        Profil.RESPONSABLE: frozenset({"ventes", "stock", "caisse"}),
    },
}


def permission_autorisee(profil: str, module: str, droit: str) -> bool:
    """Retourne False par défaut si le module, rôle ou droit n'est pas déclaré."""
    return droit in MATRICE_DROITS.get(module, {}).get(profil, frozenset())


def journaliser_refus(request, nom_vue: str) -> None:
    try:
        from apps.journal.services import enregistrer_evenement

        enregistrer_evenement(
            "ACCES_REFUSE",
            utilisateur=request.user if request.user.is_authenticated else None,
            type_objet="vue",
            identifiant_objet=nom_vue,
            adresse_ip=request.META.get("REMOTE_ADDR"),
        )
    except DatabaseError:
        logger.warning("Refus d'accès journalisé dans les logs applicatifs: %s", nom_vue)


def profils_requis(*profils: str):
    """Autorise explicitement les profils listés et refuse par défaut."""
    if not profils:
        raise ValueError("Une vue doit déclarer au moins un profil autorisé.")

    def decorator(vue):
        @login_required
        @wraps(vue)
        def wrapper(request, *args, **kwargs):
            if request.user.is_superuser or request.user.profil in profils:
                return vue(request, *args, **kwargs)
            journaliser_refus(request, vue.__name__)
            raise PermissionDenied

        wrapper.profils_autorises = frozenset(profils)
        return wrapper

    return decorator


def admin_technique_requis(vue):
    """Protège les opérations d'administration des comptes."""

    @login_required
    @wraps(vue)
    def wrapper(request, *args, **kwargs):
        user = request.user
        if user.is_superuser or user.est_admin_technique:
            return vue(request, *args, **kwargs)
        journaliser_refus(request, vue.__name__)
        raise PermissionDenied

    wrapper.profils_autorises = "ADMIN_TECHNIQUE"
    return wrapper
