"""Indicateurs agrégés par rôle, avec filtres métier appliqués côté serveur."""

from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, F, Sum
from django.utils import timezone

from apps.approvisionnement.models import CommandeFournisseur, StatutCommande
from apps.caisse.models import ArretCaisse, MoyenPaiement, Paiement
from apps.comptes.models import Profil
from apps.journal.models import JournalAudit
from apps.stock.models import Inventaire, MouvementStock, Produit, StatutInventaire
from apps.validations.models import DemandeValidation
from apps.ventes.models import Facture, LigneFacture, StatutFacture, TypeDocument


def tableau_de_bord(utilisateur):
    aujourd_hui = timezone.localdate()
    debut_mois = aujourd_hui.replace(day=1)
    contexte = {"aujourd_hui": aujourd_hui}
    profil = utilisateur.profil

    if profil == Profil.VENTE:
        factures = Facture.objects.filter(createur=utilisateur, type_document=TypeDocument.FACTURE)
        contexte.update(
            factures_statuts=factures.values("statut").annotate(nombre=Count("id")).order_by("statut"),
            brouillons=factures.filter(statut=StatutFacture.BROUILLON).select_related("client")[:8],
            rejetees=factures.filter(statut=StatutFacture.REJETEE).select_related("client")[:8],
            ventes_jour=_total_documents(factures, aujourd_hui, aujourd_hui + timedelta(days=1)),
            ventes_mois=_total_documents(factures, debut_mois, aujourd_hui + timedelta(days=1)),
        )
    elif profil == Profil.STOCK:
        contexte.update(
            alertes=Produit.objects.filter(actif=True, quantite_stock__lte=F("seuil_alerte")).select_related(
                "categorie"
            )[:12],
            commandes_a_receptionner=CommandeFournisseur.objects.filter(
                statut=StatutCommande.VALIDEE
            ).select_related("fournisseur")[:10],
            mouvements_recents=MouvementStock.objects.select_related("produit", "utilisateur")[:10],
            inventaires_en_cours=Inventaire.objects.filter(
                statut__in=[StatutInventaire.EN_COURS, StatutInventaire.ECARTS_IDENTIFIES]
            )[:10],
        )
    elif profil == Profil.CAISSE:
        paiements_jour = Paiement.objects.filter(date_heure__date=aujourd_hui)
        contexte.update(
            factures_a_encaisser=Facture.objects.filter(
                type_document=TypeDocument.FACTURE, statut__in=[StatutFacture.VALIDEE, StatutFacture.A_CREDIT]
            ).select_related("client")[:12],
            encaissements_par_moyen=[
                {
                    "moyen": libelle,
                    "total": paiements_jour.filter(moyen=code).aggregate(total=Sum("montant"))["total"]
                    or Decimal(0),
                }
                for code, libelle in MoyenPaiement.choices
            ],
            arret_du_jour=ArretCaisse.objects.filter(jour=aujourd_hui).first(),
        )
    else:
        paiements_jour = Paiement.objects.filter(date_heure__date=aujourd_hui)
        paiements_mois = Paiement.objects.filter(
            date_heure__date__gte=debut_mois, date_heure__date__lte=aujourd_hui
        )
        contexte.update(
            validations_en_attente=DemandeValidation.objects.filter(statut="EN_ATTENTE").count(),
            ca_jour=paiements_jour.aggregate(total=Sum("montant"))["total"] or Decimal(0),
            ca_mois=paiements_mois.aggregate(total=Sum("montant"))["total"] or Decimal(0),
            creances=Facture.objects.filter(statut=StatutFacture.A_CREDIT).aggregate(
                total=Sum("montant_restant_du")
            )["total"]
            or Decimal(0),
            produits_plus_vendus=LigneFacture.objects.filter(
                facture__statut__in=[StatutFacture.PAYEE, StatutFacture.SOLDEE],
                facture__date_modification__date__gte=debut_mois,
                facture__date_modification__date__lte=aujourd_hui,
            )
            .values("designation", "unite")
            .annotate(quantite=Sum("quantite"))
            .order_by("-quantite")[:8],
            ecarts_inventaire=Inventaire.objects.filter(
                statut=StatutInventaire.ECARTS_IDENTIFIES
            ).prefetch_related("lignes__produit")[:8],
            activite_services=JournalAudit.objects.filter(date_heure__date__gte=debut_mois)
            .values("type_objet")
            .annotate(nombre=Count("id"))
            .order_by("-nombre")[:8],
            derniers_evenements=JournalAudit.objects.select_related("utilisateur")[:10],
        )
    return contexte


def _total_documents(factures, debut, fin):
    return factures.filter(
        date_creation__date__gte=debut,
        date_creation__date__lt=fin,
        statut__in=[StatutFacture.PAYEE, StatutFacture.A_CREDIT, StatutFacture.SOLDEE],
    ).aggregate(total=Sum("total_net"))["total"] or Decimal(0)
