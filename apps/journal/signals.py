"""Traçabilité minimale des événements d'authentification."""

import logging

from axes.signals import user_locked_out
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db import DatabaseError
from django.dispatch import receiver

from .services import enregistrer_evenement

logger = logging.getLogger("security.audit")


def adresse_ip(request) -> str | None:
    if request is None:
        return None
    candidate = request.META.get("REMOTE_ADDR")
    return candidate or None


@receiver(user_logged_in)
def connexion_reussie(sender, request, user, **kwargs):
    enregistrer_evenement("CONNEXION_REUSSIE", utilisateur=user, adresse_ip=adresse_ip(request))


@receiver(user_logged_out)
def deconnexion(sender, request, user, **kwargs):
    enregistrer_evenement("DECONNEXION", utilisateur=user, adresse_ip=adresse_ip(request))


@receiver(user_login_failed)
def connexion_echouee(sender, credentials, request, **kwargs):
    # Les credentials, dont le mot de passe, ne sont jamais envoyés au journal.
    try:
        enregistrer_evenement("CONNEXION_ECHOUEE", adresse_ip=adresse_ip(request))
    except DatabaseError:
        logger.warning("Impossible d'ajouter l'échec de connexion au journal d'audit.")


@receiver(user_locked_out)
def compte_verrouille(sender, request, username, ip_address, **kwargs):
    from apps.comptes.models import Utilisateur

    utilisateur = Utilisateur.objects.filter(identifiant=username).first()
    enregistrer_evenement(
        "COMPTE_VERROUILLE",
        utilisateur=utilisateur,
        type_objet="Utilisateur" if utilisateur else "",
        identifiant_objet=username,
        adresse_ip=ip_address or adresse_ip(request),
    )
