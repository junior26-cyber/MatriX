from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.journal.services import enregistrer_evenement
from apps.stock.models import Produit, TypeMouvement
from apps.stock.services import enregistrer_mouvement
from apps.ventes.models import Facture, StatutFacture

from .gateways import PasserelleSimulee
from .models import ArretCaisse, MouvementCaisse, MoyenPaiement, Paiement, RegistreCaisse


class ErreurCaisse(Exception):
    pass


def _verifier_caisse_ouverte(jour):
    registre, _ = RegistreCaisse.objects.get_or_create(pk=1)
    RegistreCaisse.objects.select_for_update().get(pk=registre.pk)
    if ArretCaisse.objects.filter(jour=jour).exists():
        raise ErreurCaisse("La caisse est arrêtée pour cette journée.")


@transaction.atomic
def encaisser(*, facture_id, montant, moyen, caissier, cle_idempotence, reference_transaction=""):
    montant = Decimal(montant)
    if montant <= 0 or moyen not in MoyenPaiement.values:
        raise ErreurCaisse("Montant ou moyen de paiement invalide.")
    resultat_passerelle = PasserelleSimulee().initier(
        montant=montant, moyen=moyen, reference=reference_transaction.strip()
    )
    if not resultat_passerelle.accepte:
        raise ErreurCaisse(resultat_passerelle.message or "Paiement refusé.")
    reference_transaction = resultat_passerelle.reference
    existant = Paiement.objects.filter(cle_idempotence=cle_idempotence).first()
    if existant:
        return existant
    jour = timezone.localdate()
    _verifier_caisse_ouverte(jour)
    facture = Facture.objects.select_for_update().get(pk=facture_id)
    if facture.type_document != "FACTURE" or facture.statut not in {
        StatutFacture.VALIDEE,
        StatutFacture.A_CREDIT,
    }:
        raise ErreurCaisse("Cette facture n'est pas encaissable.")
    deja_paye = facture.paiements.aggregate(total=Sum("montant"))["total"] or Decimal(0)
    restant = facture.total_net - deja_paye
    if montant > restant:
        raise ErreurCaisse("Le paiement dépasse le montant restant dû.")
    if facture.statut == StatutFacture.VALIDEE and montant != restant:
        raise ErreurCaisse("Le paiement partiel est réservé aux ventes à crédit.")
    if not settings.PAIEMENT_MIXTE_ACTIF and facture.paiements.exclude(moyen=moyen).exists():
        raise ErreurCaisse("Les paiements mixtes ne sont pas activés.")
    recu = f"REC-{jour:%Y%m%d}-{uuid4().hex[:8].upper()}"
    try:
        with transaction.atomic():
            paiement = Paiement.objects.create(
                facture=facture,
                montant=montant,
                moyen=moyen,
                reference_transaction=reference_transaction.strip(),
                cle_idempotence=cle_idempotence,
                numero_recu=recu,
                caissier=caissier,
            )
    except IntegrityError:
        return Paiement.objects.get(cle_idempotence=cle_idempotence)
    MouvementCaisse.objects.create(
        type_mouvement=MouvementCaisse.Type.RECETTE,
        montant=montant,
        motif=f"Encaissement {facture.numero}",
        paiement=paiement,
        utilisateur=caissier,
    )
    restant -= montant
    facture.montant_restant_du = max(restant, Decimal(0))
    if restant == 0:
        facture.statut = (
            StatutFacture.PAYEE if facture.statut == StatutFacture.VALIDEE else StatutFacture.SOLDEE
        )
        if facture.statut == StatutFacture.PAYEE:
            lignes = list(facture.lignes.all())
            ids = {l.produit_id for l in lignes}
            produits = {p.pk: p for p in Produit.objects.select_for_update().filter(pk__in=ids)}
            besoins = {}
            for ligne in lignes:
                besoins[ligne.produit_id] = besoins.get(ligne.produit_id, Decimal(0)) + ligne.quantite
            for pid, qte in besoins.items():
                if pid not in produits or produits[pid].quantite_stock < qte:
                    raise ErreurCaisse("Stock devenu insuffisant; demandez une intervention du Responsable.")
            for pid, qte in besoins.items():
                enregistrer_mouvement(
                    produit_id=pid,
                    type_mouvement=TypeMouvement.SORTIE,
                    quantite=qte,
                    motif=f"Vente {facture.numero}",
                    utilisateur=caissier,
                    reference_type="FACTURE",
                    reference_id=str(facture.pk),
                )
    facture.save(update_fields=["statut", "montant_restant_du", "date_modification"])
    enregistrer_evenement(
        "PAIEMENT_ENREGISTRE",
        utilisateur=caissier,
        type_objet="Paiement",
        identifiant_objet=paiement.pk,
        details={"recu": recu, "montant": str(montant)},
    )
    return paiement


@transaction.atomic
def enregistrer_depense(*, montant, motif, utilisateur):
    jour = timezone.localdate()
    _verifier_caisse_ouverte(jour)
    montant = Decimal(montant)
    motif = motif.strip()
    if montant <= 0 or not motif:
        raise ErreurCaisse("Un montant positif et un motif sont obligatoires.")
    mouvement = MouvementCaisse.objects.create(
        type_mouvement=MouvementCaisse.Type.DEPENSE, montant=montant, motif=motif, utilisateur=utilisateur
    )
    enregistrer_evenement(
        "DEPENSE_CAISSE",
        utilisateur=utilisateur,
        type_objet="MouvementCaisse",
        identifiant_objet=mouvement.pk,
        details={"montant": str(montant)},
    )
    return mouvement


@transaction.atomic
def arreter_caisse(*, utilisateur):
    jour = timezone.localdate()
    _verifier_caisse_ouverte(jour)
    paiements = Paiement.objects.filter(date_heure__date=jour)
    totaux = {
        moyen: str(paiements.filter(moyen=moyen).aggregate(total=Sum("montant"))["total"] or 0)
        for moyen in MoyenPaiement.values
    }
    recettes = (
        MouvementCaisse.objects.filter(
            date_heure__date=jour, type_mouvement=MouvementCaisse.Type.RECETTE
        ).aggregate(total=Sum("montant"))["total"]
        or 0
    )
    depenses = (
        MouvementCaisse.objects.filter(
            date_heure__date=jour, type_mouvement=MouvementCaisse.Type.DEPENSE
        ).aggregate(total=Sum("montant"))["total"]
        or 0
    )
    arret = ArretCaisse.objects.create(
        jour=jour,
        totaux_par_moyen=totaux,
        total_recettes=recettes,
        total_depenses=depenses,
        caissier=utilisateur,
    )
    enregistrer_evenement(
        "ARRET_CAISSE",
        utilisateur=utilisateur,
        type_objet="ArretCaisse",
        identifiant_objet=arret.pk,
        details={"jour": str(jour), "totaux": totaux},
    )
    return arret
