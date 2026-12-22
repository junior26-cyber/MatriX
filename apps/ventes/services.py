from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.journal.services import enregistrer_evenement
from apps.stock.models import Produit

from .models import Facture, LigneFacture, SequenceDocument, StatutFacture, TypeDocument, TypeRemise


class ErreurVente(Exception):
    pass


def _recalculer(facture):
    brut = sum((l.total_ligne for l in facture.lignes.all()), Decimal(0))
    remise = facture.remise
    if facture.type_remise == TypeRemise.POURCENT:
        if remise > 100:
            raise ErreurVente("La remise en pourcentage ne peut pas dépasser 100 %.")
        montant = (brut * remise / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    elif facture.type_remise == TypeRemise.MONTANT:
        montant = remise.quantize(Decimal(1), rounding=ROUND_HALF_UP)
    else:
        montant = Decimal(0)
    if montant > brut:
        raise ErreurVente("La remise ne peut pas dépasser le total brut.")
    facture.total_brut = brut
    facture.montant_remise = montant
    facture.total_net = brut - montant
    facture.save(update_fields=["total_brut", "montant_remise", "total_net", "date_modification"])
    return facture


@transaction.atomic
def creer_document(*, client, utilisateur, type_document=TypeDocument.FACTURE, source=None):
    facture = Facture.objects.create(
        client=client, createur=utilisateur, type_document=type_document, document_source=source
    )
    if source:
        for ligne in source.lignes.all():
            LigneFacture.objects.create(
                facture=facture,
                produit=ligne.produit,
                designation=ligne.designation,
                unite=ligne.unite,
                quantite=ligne.quantite,
                prix_unitaire=ligne.prix_unitaire,
                total_ligne=ligne.total_ligne,
            )
        _recalculer(facture)
    enregistrer_evenement(
        "DOCUMENT_VENTE_CREE",
        utilisateur=utilisateur,
        type_objet="Facture",
        identifiant_objet=facture.pk,
        details={"type": type_document, "client": str(client.pk)},
    )
    return facture


@transaction.atomic
def ajouter_ligne(*, facture_id, produit_id, quantite, utilisateur):
    facture = Facture.objects.select_for_update().get(pk=facture_id)
    if facture.createur_id != utilisateur.pk or facture.statut != StatutFacture.BROUILLON:
        raise ErreurVente("Seul le créateur peut modifier un brouillon.")
    produit = Produit.objects.get(pk=produit_id, actif=True)
    quantite = Decimal(quantite)
    if quantite <= 0:
        raise ErreurVente("La quantité doit être positive.")
    ligne, _ = LigneFacture.objects.update_or_create(
        facture=facture,
        produit=produit,
        defaults={
            "designation": produit.designation,
            "unite": produit.unite,
            "quantite": quantite,
            "prix_unitaire": produit.prix_unitaire,
            "total_ligne": (quantite * produit.prix_unitaire).quantize(Decimal(1), rounding=ROUND_HALF_UP),
        },
    )
    _recalculer(facture)
    return ligne


@transaction.atomic
def appliquer_remise(*, facture_id, utilisateur, type_remise, remise):
    facture = Facture.objects.select_for_update().get(pk=facture_id)
    if facture.createur_id != utilisateur.pk or facture.statut != StatutFacture.BROUILLON:
        raise ErreurVente("Seul le créateur peut modifier la remise d'un brouillon.")
    remise = Decimal(remise)
    if remise < 0 or (type_remise == TypeRemise.POURCENT and remise > 100):
        raise ErreurVente("La valeur de remise est invalide.")
    if type_remise not in TypeRemise.values:
        raise ErreurVente("Le type de remise est invalide.")
    brut = sum((ligne.total_ligne for ligne in facture.lignes.all()), Decimal(0))
    taux = remise if type_remise == TypeRemise.POURCENT else (remise * 100 / brut if brut else Decimal(0))
    seuil = Decimal(settings.SEUIL_REMISE_EXCEPTIONNELLE)
    if seuil > 0 and taux > seuil:
        from apps.validations.models import TypeDemande
        from apps.validations.services import ErreurValidation, creer_demande

        try:
            creer_demande(
                type_demande=TypeDemande.REMISE,
                objet_id=facture.pk,
                demandeur=utilisateur,
                donnees={"type_remise": type_remise, "remise": str(remise)},
            )
        except ErreurValidation as erreur:
            raise ErreurVente(str(erreur)) from erreur
        return False
    facture.type_remise = type_remise
    facture.remise = remise
    _recalculer(facture)
    facture.save(update_fields=["type_remise", "remise"])
    enregistrer_evenement(
        "REMISE_APPLIQUEE",
        utilisateur=utilisateur,
        type_objet="Facture",
        identifiant_objet=facture.pk,
        details={"type": type_remise, "valeur": str(remise)},
    )
    return True


@transaction.atomic
def demander_annulation(*, facture_id, utilisateur, motif):
    facture = Facture.objects.select_for_update().get(pk=facture_id)
    if facture.createur_id != utilisateur.pk or facture.statut not in {
        StatutFacture.VALIDEE,
        StatutFacture.PAYEE,
        StatutFacture.A_CREDIT,
        StatutFacture.SOLDEE,
    }:
        raise ErreurVente("Cette facture ne peut pas faire l'objet d'une demande d'annulation.")
    motif = motif.strip()
    if not motif:
        raise ErreurVente("Le motif d'annulation est obligatoire.")
    from apps.validations.models import TypeDemande
    from apps.validations.services import ErreurValidation, creer_demande

    try:
        return creer_demande(
            type_demande=TypeDemande.ANNULATION, objet_id=facture.pk, demandeur=utilisateur, motif=motif
        )
    except ErreurValidation as erreur:
        raise ErreurVente(str(erreur)) from erreur


@transaction.atomic
def soumettre_document(*, facture_id, utilisateur, demander_credit=False):
    facture = Facture.objects.select_for_update().get(pk=facture_id)
    if facture.createur_id != utilisateur.pk or facture.statut != StatutFacture.BROUILLON:
        raise ErreurVente("Seul le créateur peut soumettre son brouillon.")
    if not facture.lignes.exists():
        raise ErreurVente("Ajoutez au moins un produit avant de soumettre.")
    _recalculer(facture)
    if facture.type_document == TypeDocument.FACTURE:
        lignes = list(facture.lignes.all())
        produits = {
            produit.pk: produit
            for produit in Produit.objects.select_for_update().filter(
                pk__in=[ligne.produit_id for ligne in lignes]
            )
        }
        quantites = {}
        for ligne in lignes:
            quantites[ligne.produit_id] = quantites.get(ligne.produit_id, Decimal(0)) + ligne.quantite
        for produit_id, quantite in quantites.items():
            if produit_id not in produits or produits[produit_id].quantite_stock < quantite:
                designation = lignes[0].designation
                for ligne in lignes:
                    if ligne.produit_id == produit_id:
                        designation = ligne.designation
                        break
                raise ErreurVente(f"Stock insuffisant pour {designation}.")
        if demander_credit:
            from apps.clients.models import TypeClient

            if facture.client.type_client != TypeClient.APPEL_OFFRES:
                raise ErreurVente("La vente à crédit est réservée aux clients d'appel d'offres.")
    annee = timezone.localdate().year
    sequence, _ = SequenceDocument.objects.select_for_update().get_or_create(
        type_document=facture.type_document, annee=annee
    )
    sequence.dernier_numero += 1
    sequence.save(update_fields=["dernier_numero"])
    prefixes = {TypeDocument.DEVIS: "DEV", TypeDocument.PRO_FORMA: "PRO", TypeDocument.FACTURE: "FAC"}
    facture.numero = f"{prefixes[facture.type_document]}-{annee}-{sequence.dernier_numero:05d}"
    facture.statut = (
        StatutFacture.EN_ATTENTE_VALIDATION
        if facture.type_document == TypeDocument.FACTURE
        else StatutFacture.VALIDEE
    )
    facture.save(update_fields=["numero", "statut", "date_modification"])
    if facture.type_document == TypeDocument.FACTURE:
        from apps.validations.models import TypeDemande
        from apps.validations.services import creer_demande

        creer_demande(
            type_demande=TypeDemande.FACTURE,
            objet_id=facture.pk,
            demandeur=utilisateur,
            donnees={"credit": demander_credit},
        )
    enregistrer_evenement(
        "DOCUMENT_VENTE_SOUMIS",
        utilisateur=utilisateur,
        type_objet="Facture",
        identifiant_objet=facture.pk,
        details={"numero": facture.numero, "total": str(facture.total_net)},
    )
    return facture
