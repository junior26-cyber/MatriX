"""Filtres et helpers purement présentationnels pour l'interface MatriX."""

from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()

STATUT_VARIANTS = {
    # Factures & documents de vente
    "BROUILLON": "neutral",
    "Brouillon": "neutral",
    "EN_ATTENTE_VALIDATION": "warning",
    "En attente de validation": "warning",
    "EN_ATTENTE": "warning",
    "En attente": "warning",
    "VALIDEE": "success",
    "Validée": "success",
    "VALIDE": "success",
    "Validé": "success",
    "PAYEE": "success",
    "Payée": "success",
    "A_CREDIT": "info",
    "À crédit": "info",
    "SOLDEE": "success",
    "Soldée": "success",
    "REJETEE": "danger",
    "Rejetée": "danger",
    "REFUSEE": "danger",
    "Refusée": "danger",
    "ANNULEE": "danger",
    "Annulée": "danger",
    # Commandes & réceptions
    "RECEPTIONNEE": "success",
    "Réceptionnée": "success",
    # Inventaires & stock
    "EN_COURS": "info",
    "En cours": "info",
    "ECARTS_IDENTIFIES": "warning",
    "Écarts identifiés": "warning",
    "Disponible": "success",
    "Alerte": "warning",
    "Inactif": "neutral",
    # Validations & comptes
    "ACCEPTEE": "success",
    "Acceptée": "success",
    "Actif": "success",
    "Désactivé": "danger",
    # Mouvements
    "ENTREE": "success",
    "Entrée": "success",
    "SORTIE": "warning",
    "Sortie": "warning",
    "AJUSTEMENT": "info",
    "Ajustement": "info",
    "RECETTE": "success",
    "Recette": "success",
    "DEPENSE": "danger",
    "Dépense": "danger",
}

PROFIL_VARIANTS = {
    "VENTE": "vente",
    "STOCK": "stock",
    "CAISSE": "caisse",
    "RESPONSABLE": "responsable",
}

AUDIT_LABELS = {
    "DOCUMENT_VENTE_CREE": "Document créé",
    "DOCUMENT_VENTE_SOUMIS": "Document soumis à validation",
    "REMISE_APPLIQUEE": "Remise appliquée",
    "PAIEMENT_ENREGISTRE": "Paiement encaissé",
    "DEPENSE_CAISSE": "Dépense enregistrée",
    "ARRET_CAISSE": "Arrêt de caisse clôturé",
    "COMMANDE_FOURNISSEUR_CREEE": "Commande fournisseur créée",
    "RECEPTION_SAISIEE": "Réception enregistrée",
    "RECEPTION_VALIDEE": "Réception validée en stock",
    "INVENTAIRE_CREE": "Inventaire initialisé",
    "COMPTAGE_INVENTAIRE": "Comptage saisi",
    "INVENTAIRE_SOUMIS": "Écarts calculés et soumis",
    "DEMANDE_VALIDATION_CREEE": "Demande envoyée au Responsable",
    "DEMANDE_VALIDATION_DECIDEE": "Décision du Responsable",
}


def _to_decimal(value) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _group_fr(integer_part: str) -> str:
    sign = ""
    if integer_part.startswith("-"):
        sign = "-"
        integer_part = integer_part[1:]
    groups = []
    while integer_part:
        groups.append(integer_part[-3:])
        integer_part = integer_part[:-3]
    return sign + "\u00a0".join(reversed(groups))


@register.filter
def fcfa(value) -> str:
    """Formate un montant XOF (FCFA) sans altérer sa valeur source."""
    dec = _to_decimal(value)
    if dec is None:
        return "0 FCFA"
    rounded = dec.quantize(Decimal(1))
    return f"{_group_fr(str(rounded))} FCFA"


@register.filter
def quantite_fr(value) -> str:
    """Formate une quantité numérique en français avec séparateur de milliers."""
    dec = _to_decimal(value)
    if dec is None:
        return "—"
    normalized = dec.normalize()
    text = format(normalized, "f")
    if "." in text:
        entier, frac = text.split(".", 1)
        frac = frac.rstrip("0")
        if frac:
            return f"{_group_fr(entier)},{frac}"
        return _group_fr(entier)
    return _group_fr(text)


@register.filter
def statut_variant(value) -> str:
    """Retourne le variant visuel sémantique d'un statut métier."""
    return STATUT_VARIANTS.get(str(value or "").strip(), "neutral")


@register.filter
def profil_variant(value) -> str:
    """Retourne la classe de profil associée (vente/stock/caisse/responsable)."""
    return PROFIL_VARIANTS.get(str(value or "").strip(), "responsable")


@register.filter
def audit_action_label(action) -> str:
    """Libellé lisible d'une action du journal d'audit."""
    key = str(action or "").strip()
    return AUDIT_LABELS.get(key, key.replace("_", " ").capitalize())


@register.filter
def abs_val(value):
    """Valeur absolue purement présentationnelle."""
    dec = _to_decimal(value)
    return abs(dec) if dec is not None else 0
