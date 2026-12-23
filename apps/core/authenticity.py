"""Signature cryptographique HMAC-SHA256 pour la vérification d'authenticité des documents."""

from __future__ import annotations

import hashlib
import hmac
from urllib.parse import urlencode

from django.conf import settings
from django.urls import reverse

TOKEN_LENGTH = 24


def _secret_key_bytes() -> bytes:
    return settings.SECRET_KEY.encode("utf-8")


def _charge_facture(facture) -> str:
    return "|".join(
        [
            "facture",
            str(facture.pk),
            str(facture.numero or "BROUILLON"),
            str(facture.type_document),
            str(facture.statut),
            str(facture.total_net),
            facture.date_creation.date().isoformat(),
        ]
    )


def _charge_recu(paiement) -> str:
    return "|".join(
        [
            "recu",
            str(paiement.pk),
            str(paiement.numero_recu),
            str(paiement.facture.numero or ""),
            str(paiement.montant),
            str(paiement.moyen),
            paiement.date_heure.date().isoformat(),
        ]
    )


def calculer_signature_document(type_doc: str, objet) -> str:
    """Calcule une empreinte HMAC-SHA256 déterministe sur les champs critiques du document."""
    if type_doc == "facture":
        charge = _charge_facture(objet)
    elif type_doc == "recu":
        charge = _charge_recu(objet)
    else:
        raise ValueError(f"Type de document non supporté : {type_doc}")
    digest = hmac.new(_secret_key_bytes(), charge.encode("utf-8"), hashlib.sha256).hexdigest().upper()
    return digest[:TOKEN_LENGTH]


def verifier_signature_document(type_doc: str, objet, signature: str) -> bool:
    """Vérifie en temps constant qu'une signature correspond au document."""
    if not signature:
        return False
    attendue = calculer_signature_document(type_doc, objet)
    recue = str(signature).strip().upper()
    return hmac.compare_digest(attendue, recue)


def formater_code_controle(signature: str) -> str:
    """Regroupe la signature par blocs de 4 caractères pour la lecture humaine."""
    clean = str(signature).upper().replace("-", "")
    return "-".join(clean[index : index + 4] for index in range(0, len(clean), 4))


def url_verification(request, type_doc: str, objet) -> str:
    """Construit l'URL absolue de vérification publique embarquée dans le QR code."""
    signature = calculer_signature_document(type_doc, objet)
    path = reverse("verifier_document", kwargs={"type_doc": type_doc, "doc_id": objet.pk})
    query = urlencode({"sig": signature})
    return request.build_absolute_uri(f"{path}?{query}")


def masquer_nom_client(nom: str) -> str:
    """Masque partiellement le nom client sur la page publique de vérification."""
    mots = (nom or "").strip().split()
    if not mots:
        return "Client MatriX"
    masques = []
    for mot in mots:
        if len(mot) <= 2:
            masques.append(mot[0] + "*")
        else:
            masques.append(f"{mot[:2]}{'*' * min(len(mot) - 2, 4)}")
    return " ".join(masques)
