"""Prévision de rupture de stock et calcul des quantités de réapprovisionnement suggérées.

Module en lecture seule : ne modifie ni les quantités en stock ni les circuits de validation.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from django.db.models import Sum
from django.utils import timezone

from apps.stock.models import MouvementStock, Produit, TypeMouvement

from .models import LigneCommande

HORIZON_ANALYSE_JOURS = 30
CIBLE_COUVERTURE_DEFAUT = 30
SEUIL_JOURS_CRITIQUE = Decimal(7)
SEUIL_JOURS_SURVEILLANCE = Decimal(15)

ORDRE_RISQUE = {
    "RUPTURE": 0,
    "CRITIQUE": 1,
    "A_SURVEILLER": 2,
    "SAIN": 3,
}

LABELS_RISQUE = {
    "RUPTURE": ("Rupture", "danger"),
    "CRITIQUE": ("Critique", "danger"),
    "A_SURVEILLER": ("À surveiller", "warning"),
    "SAIN": ("Sain", "success"),
}


def calculer_previsions_stock(
    *,
    horizon_jours: int = HORIZON_ANALYSE_JOURS,
    cible_jours: int = CIBLE_COUVERTURE_DEFAUT,
) -> dict:
    """Calcule l'autonomie estimée et la quantité à commander pour chaque produit actif."""
    cible_jours = max(7, min(int(cible_jours), 90))
    horizon_jours = max(7, min(int(horizon_jours), 90))
    date_debut = timezone.localdate() - timedelta(days=horizon_jours - 1)

    sorties_map: dict = dict(
        MouvementStock.objects.filter(
            type_mouvement=TypeMouvement.SORTIE,
            date_heure__date__gte=date_debut,
        )
        .values("produit_id")
        .annotate(total=Sum("quantite"))
        .values_list("produit_id", "total")
    )

    # Dernier fournisseur connu par produit (indicatif)
    derniers_fournisseurs: dict = {}
    lignes_cmd = (
        LigneCommande.objects.select_related("commande__fournisseur")
        .order_by("-commande__date_creation")
        .values_list("produit_id", "commande__fournisseur_id", "commande__fournisseur__nom")
    )
    for prod_id, fourn_id, fourn_nom in lignes_cmd:
        if prod_id not in derniers_fournisseurs:
            derniers_fournisseurs[prod_id] = (fourn_id, fourn_nom)

    produits = Produit.objects.filter(actif=True).select_related("categorie").order_by("designation")
    lignes: list[dict] = []
    budget_estime = Decimal(0)
    nb_rupture = 0
    nb_critique = 0
    nb_a_surveiller = 0
    nb_a_commander = 0

    for produit in produits:
        sorties = Decimal(sorties_map.get(produit.pk) or 0)
        conso_jour = (sorties / Decimal(horizon_jours)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        if conso_jour > 0:
            jours_restants = (produit.quantite_stock / conso_jour).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP
            )
        else:
            jours_restants = None

        sous_seuil = produit.quantite_stock <= produit.seuil_alerte
        en_rupture = produit.quantite_stock <= 0

        if en_rupture:
            risque = "RUPTURE"
            nb_rupture += 1
        elif sous_seuil or (jours_restants is not None and jours_restants <= SEUIL_JOURS_CRITIQUE):
            risque = "CRITIQUE"
            nb_critique += 1
        elif jours_restants is not None and jours_restants <= SEUIL_JOURS_SURVEILLANCE:
            risque = "A_SURVEILLER"
            nb_a_surveiller += 1
        else:
            risque = "SAIN"

        a_commander = risque in {"RUPTURE", "CRITIQUE", "A_SURVEILLER"}
        if a_commander:
            besoin_couverture = (conso_jour * Decimal(cible_jours)).to_integral_value(rounding=ROUND_CEILING)
            besoin_seuil = (produit.seuil_alerte * Decimal(2)).to_integral_value(rounding=ROUND_CEILING)
            cible_stock = max(besoin_couverture, besoin_seuil)
            quantite_suggeree = max(cible_stock - produit.quantite_stock, Decimal(1)).to_integral_value(
                rounding=ROUND_CEILING
            )
            nb_a_commander += 1
        else:
            quantite_suggeree = Decimal(0)

        cout_estime = (quantite_suggeree * produit.prix_unitaire).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
        budget_estime += cout_estime

        risque_label, risque_variant = LABELS_RISQUE[risque]
        fourn_info = derniers_fournisseurs.get(produit.pk)
        taux_couverture = (
            min(int((jours_restants / Decimal(cible_jours)) * 100), 100)
            if jours_restants is not None
            else (0 if en_rupture else 100)
        )

        lignes.append(
            {
                "produit": produit,
                "sorties_30j": sorties,
                "conso_jour": conso_jour,
                "jours_restants": jours_restants,
                "taux_couverture": taux_couverture,
                "sous_seuil": sous_seuil,
                "risque": risque,
                "risque_label": risque_label,
                "risque_variant": risque_variant,
                "a_commander": a_commander,
                "quantite_suggeree": quantite_suggeree,
                "cout_estime": cout_estime,
                "dernier_fournisseur_id": fourn_info[0] if fourn_info else None,
                "dernier_fournisseur_nom": fourn_info[1] if fourn_info else "",
            }
        )

    lignes.sort(
        key=lambda item: (
            ORDRE_RISQUE[item["risque"]],
            item["jours_restants"] if item["jours_restants"] is not None else Decimal(99999),
            item["produit"].designation,
        )
    )

    return {
        "lignes": lignes,
        "horizon_jours": horizon_jours,
        "cible_jours": cible_jours,
        "nb_rupture": nb_rupture,
        "nb_critique": nb_critique,
        "nb_a_surveiller": nb_a_surveiller,
        "nb_a_commander": nb_a_commander,
        "budget_estime": budget_estime,
    }
