"""Requêtes agrégées des rapports, avec périmètre utilisateur explicite."""

from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Sum

from apps.approvisionnement.models import CommandeFournisseur
from apps.caisse.models import MouvementCaisse, MoyenPaiement, Paiement
from apps.comptes.models import Profil
from apps.stock.models import MouvementStock, Produit
from apps.ventes.models import Facture, LigneFacture


def rapport_ventes(utilisateur, debut, fin):
    factures = Facture.objects.filter(
        type_document="FACTURE", date_creation__date__gte=debut, date_creation__date__lte=fin
    )
    if utilisateur.profil == Profil.VENTE:
        factures = factures.filter(createur=utilisateur)
    reconnues = factures.filter(statut__in=["PAYEE", "A_CREDIT", "SOLDEE"])
    total = reconnues.aggregate(total=Sum("total_net"))["total"] or Decimal(0)
    produits = (
        LigneFacture.objects.filter(facture__in=reconnues)
        .values("designation", "unite")
        .annotate(quantite=Sum("quantite"), montant=Sum("total_ligne"))
        .order_by("-montant")[:20]
    )
    return {
        "factures": factures.select_related("client", "createur").order_by("-date_creation"),
        "total": total,
        "produits": produits,
    }


def rapport_stock(debut, fin):
    produits = (
        Produit.objects.select_related("categorie")
        .filter(actif=True)
        .annotate(
            valeur_stock=ExpressionWrapper(
                F("quantite_stock") * F("prix_unitaire"),
                output_field=DecimalField(max_digits=28, decimal_places=0),
            )
        )
    )
    mouvements = MouvementStock.objects.filter(date_heure__date__gte=debut, date_heure__date__lte=fin)
    valorisation = produits.aggregate(
        total=Sum(
            ExpressionWrapper(
                F("quantite_stock") * F("prix_unitaire"),
                output_field=DecimalField(max_digits=28, decimal_places=0),
            )
        )
    )["total"] or Decimal(0)
    par_type = mouvements.values("type_mouvement").annotate(nombre=Sum("quantite")).order_by("type_mouvement")
    commandes = CommandeFournisseur.objects.filter(statut="VALIDEE").select_related("fournisseur")
    return {
        "produits": produits,
        "mouvements": mouvements.select_related("produit", "utilisateur")[:100],
        "par_type": par_type,
        "valorisation": valorisation,
        "commandes_a_receptionner": commandes,
    }


def rapport_caisse(debut, fin):
    paiements = Paiement.objects.filter(date_heure__date__gte=debut, date_heure__date__lte=fin)
    depenses = MouvementCaisse.objects.filter(
        type_mouvement=MouvementCaisse.Type.DEPENSE, date_heure__date__gte=debut, date_heure__date__lte=fin
    )
    par_moyen = [
        {
            "moyen": label,
            "total": paiements.filter(moyen=code).aggregate(total=Sum("montant"))["total"] or Decimal(0),
        }
        for code, label in MoyenPaiement.choices
    ]
    total_recettes = sum((ligne["total"] for ligne in par_moyen), Decimal(0))
    return {
        "par_moyen": par_moyen,
        "total_recettes": total_recettes,
        "depenses": depenses.aggregate(total=Sum("montant"))["total"] or Decimal(0),
        "paiements": paiements.select_related("facture", "caissier").order_by("-date_heure")[:100],
        "mouvements_depenses": depenses.select_related("utilisateur").order_by("-date_heure")[:100],
    }
