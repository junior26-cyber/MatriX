"""Écritures d'audit centralisées et vérification de la chaîne."""

import hashlib
import json
from typing import Any

from django.db import transaction
from django.utils import timezone

from .models import JournalAudit


def enregistrer_evenement(
    action: str,
    *,
    utilisateur=None,
    type_objet: str = "",
    identifiant_objet: str | int = "",
    details: dict[str, Any] | None = None,
    adresse_ip: str | None = None,
) -> JournalAudit:
    """Ajoute une entrée liée par SHA-256 à l'événement précédent."""
    with transaction.atomic():
        precedente = JournalAudit.objects.select_for_update().order_by("-id").first()
        date_heure = timezone.now()
        empreinte_precedente = precedente.empreinte if precedente else ""
        contenu = {
            "date_heure": date_heure.isoformat(),
            "identifiant_utilisateur": utilisateur.identifiant if utilisateur else "",
            "action": action,
            "type_objet": type_objet,
            "identifiant_objet": str(identifiant_objet),
            "details": details or {},
            "adresse_ip": adresse_ip,
            "empreinte_precedente": empreinte_precedente,
        }
        empreinte = hashlib.sha256(
            json.dumps(contenu, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()
        entree = JournalAudit(
            date_heure=date_heure,
            utilisateur=utilisateur,
            identifiant_utilisateur=utilisateur.identifiant if utilisateur else "",
            action=action,
            type_objet=type_objet,
            identifiant_objet=str(identifiant_objet),
            details=details or {},
            adresse_ip=adresse_ip,
            empreinte_precedente=empreinte_precedente,
            empreinte=empreinte,
        )
        entree.save(force_insert=True)
        return entree


def verifier_chaine() -> tuple[bool, int | None]:
    """Vérifie les liens et empreintes, renvoie le premier ID invalide."""
    precedente = ""
    for entree in JournalAudit.objects.order_by("id").iterator():
        contenu = {
            "date_heure": entree.date_heure.isoformat(),
            "identifiant_utilisateur": entree.identifiant_utilisateur,
            "action": entree.action,
            "type_objet": entree.type_objet,
            "identifiant_objet": entree.identifiant_objet,
            "details": entree.details,
            "adresse_ip": entree.adresse_ip,
            "empreinte_precedente": precedente,
        }
        calculee = hashlib.sha256(
            json.dumps(contenu, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()
        if entree.empreinte_precedente != precedente or entree.empreinte != calculee:
            return False, entree.pk
        precedente = entree.empreinte
    return True, None
