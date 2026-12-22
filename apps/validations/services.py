from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.clients.models import TypeClient
from apps.comptes.models import Profil
from apps.journal.services import enregistrer_evenement
from apps.stock.models import Inventaire, Produit, StatutInventaire, TypeMouvement
from apps.stock.services import enregistrer_mouvement
from apps.ventes.models import Facture, StatutFacture

from .models import DemandeValidation, StatutDemande, TypeDemande


class ErreurValidation(Exception):
    pass


@transaction.atomic
def creer_demande(*, type_demande, objet_id, demandeur, motif="", donnees=None):
    if type_demande not in TypeDemande.values:
        raise ErreurValidation("Type de demande invalide.")
    if DemandeValidation.objects.filter(
        type_demande=type_demande, objet_id=str(objet_id), statut=StatutDemande.EN_ATTENTE
    ).exists():
        raise ErreurValidation("Une demande de validation est déjà en attente.")
    demande = DemandeValidation.objects.create(
        type_demande=type_demande,
        objet_id=str(objet_id),
        demandeur=demandeur,
        motif=motif.strip(),
        donnees=donnees or {},
    )
    enregistrer_evenement(
        "DEMANDE_VALIDATION_CREEE",
        utilisateur=demandeur,
        type_objet="DemandeValidation",
        identifiant_objet=demande.pk,
        details={"type": type_demande, "objet": str(objet_id)},
    )
    return demande


def _sortie_stock_facture(facture, utilisateur):
    lignes = list(facture.lignes.all())
    quantites = {}
    for ligne in lignes:
        quantites[ligne.produit_id] = quantites.get(ligne.produit_id, Decimal(0)) + ligne.quantite
    produits = {p.pk: p for p in Produit.objects.select_for_update().filter(pk__in=quantites)}
    for produit_id, quantite in quantites.items():
        if produit_id not in produits or produits[produit_id].quantite_stock < quantite:
            raise ErreurValidation("Stock insuffisant pour autoriser cette opération.")
    for produit_id, quantite in quantites.items():
        enregistrer_mouvement(
            produit_id=produit_id,
            type_mouvement=TypeMouvement.SORTIE,
            quantite=quantite,
            motif=f"Vente à crédit {facture.numero}",
            utilisateur=utilisateur,
            reference_type="FACTURE",
            reference_id=str(facture.pk),
        )


@transaction.atomic
def decider_demande(*, demande_id, decideur, accepter, motif=""):
    if decideur.profil != Profil.RESPONSABLE and not decideur.is_superuser:
        raise ErreurValidation("Seul le Responsable peut décider.")
    demande = DemandeValidation.objects.select_for_update().get(pk=demande_id)
    if demande.statut != StatutDemande.EN_ATTENTE:
        raise ErreurValidation("Cette demande a déjà été traitée.")
    if demande.demandeur_id == decideur.pk:
        raise ErreurValidation("Le demandeur ne peut pas valider sa propre demande.")
    if not accepter and not motif.strip():
        raise ErreurValidation("Un motif est obligatoire pour refuser.")
    if accepter:
        if demande.type_demande == TypeDemande.ANNULATION:
            from apps.caisse.models import RegistreCaisse

            RegistreCaisse.objects.select_for_update().get(pk=1)
        _executer(demande, decideur)
        demande.statut = StatutDemande.ACCEPTEE
    else:
        _refuser_objet(demande, motif.strip())
        demande.statut = StatutDemande.REFUSEE
    demande.decideur = decideur
    demande.date_decision = timezone.now()
    demande.motif_decision = motif.strip()
    demande.save(update_fields=["statut", "decideur", "date_decision", "motif_decision"])
    enregistrer_evenement(
        "DEMANDE_VALIDATION_DECIDEE",
        utilisateur=decideur,
        type_objet="DemandeValidation",
        identifiant_objet=demande.pk,
        details={"decision": demande.statut, "motif": motif.strip()},
    )
    return demande


def _executer(demande, decideur):
    if demande.type_demande in {TypeDemande.FACTURE, TypeDemande.CREDIT, TypeDemande.ANNULATION}:
        facture = Facture.objects.select_for_update().get(pk=demande.objet_id)
        if demande.type_demande == TypeDemande.FACTURE:
            if facture.statut != StatutFacture.EN_ATTENTE_VALIDATION:
                raise ErreurValidation("La facture n'est plus en attente.")
            if demande.donnees.get("credit"):
                if facture.client.type_client != TypeClient.APPEL_OFFRES:
                    raise ErreurValidation("Le crédit est réservé aux appels d'offres.")
                _sortie_stock_facture(facture, decideur)
                facture.statut = StatutFacture.A_CREDIT
                facture.montant_restant_du = facture.total_net
            else:
                facture.statut = StatutFacture.VALIDEE
                facture.montant_restant_du = facture.total_net
        elif demande.type_demande == TypeDemande.CREDIT:
            if (
                facture.client.type_client != TypeClient.APPEL_OFFRES
                or facture.statut != StatutFacture.EN_ATTENTE_VALIDATION
            ):
                raise ErreurValidation("Le crédit est réservé à une facture d'appel d'offres en attente.")
            _sortie_stock_facture(facture, decideur)
            facture.statut = StatutFacture.A_CREDIT
            facture.montant_restant_du = facture.total_net
        else:
            if facture.statut not in {
                StatutFacture.VALIDEE,
                StatutFacture.PAYEE,
                StatutFacture.A_CREDIT,
                StatutFacture.SOLDEE,
            }:
                raise ErreurValidation("Cette facture ne peut plus être annulée.")
            ancien_statut = facture.statut
            if ancien_statut in {StatutFacture.PAYEE, StatutFacture.A_CREDIT, StatutFacture.SOLDEE}:
                for ligne in facture.lignes.all():
                    enregistrer_mouvement(
                        produit_id=ligne.produit_id,
                        type_mouvement=TypeMouvement.ENTREE,
                        quantite=ligne.quantite,
                        motif=f"Retour après annulation {facture.numero}",
                        utilisateur=decideur,
                        reference_type="ANNULATION",
                        reference_id=str(facture.pk),
                    )
                from django.db.models import Sum

                montant_rembourse = facture.paiements.aggregate(total=Sum("montant"))["total"] or Decimal(0)
                if montant_rembourse:
                    from apps.caisse.services import ErreurCaisse, enregistrer_depense

                    try:
                        enregistrer_depense(
                            montant=montant_rembourse,
                            motif=f"Remboursement après annulation {facture.numero}",
                            utilisateur=decideur,
                        )
                    except ErreurCaisse as erreur:
                        raise ErreurValidation(str(erreur)) from erreur
            facture.statut = StatutFacture.ANNULEE
            facture.montant_restant_du = Decimal(0)
        facture.validateur = decideur
        facture.save(update_fields=["statut", "validateur", "montant_restant_du", "date_modification"])
        return
    if demande.type_demande == TypeDemande.INVENTAIRE:
        inventaire = Inventaire.objects.select_for_update().get(pk=demande.objet_id)
        if inventaire.statut != StatutInventaire.ECARTS_IDENTIFIES:
            raise ErreurValidation("L'inventaire n'est pas prêt à être validé.")
        for ligne in inventaire.lignes.select_related("produit"):
            if ligne.ecart:
                enregistrer_mouvement(
                    produit_id=ligne.produit_id,
                    type_mouvement=TypeMouvement.AJUSTEMENT,
                    quantite=ligne.ecart,
                    motif=f"Ajustement inventaire {inventaire.pk}",
                    utilisateur=decideur,
                    reference_type="INVENTAIRE",
                    reference_id=str(inventaire.pk),
                )
        inventaire.statut = StatutInventaire.VALIDE
        inventaire.validateur = decideur
        inventaire.save(update_fields=["statut", "validateur"])
        return
    if demande.type_demande == TypeDemande.COMMANDE:
        from apps.approvisionnement.models import CommandeFournisseur, StatutCommande

        commande = CommandeFournisseur.objects.select_for_update().get(pk=demande.objet_id)
        if commande.statut != StatutCommande.EN_ATTENTE_VALIDATION:
            raise ErreurValidation("La commande n'est plus en attente.")
        commande.statut = StatutCommande.VALIDEE
        commande.save(update_fields=["statut"])
        return
    if demande.type_demande == TypeDemande.RECEPTION:
        from apps.approvisionnement.services import valider_reception

        valider_reception(reception_id=demande.objet_id, utilisateur=decideur)
        return
    if demande.type_demande == TypeDemande.REMISE:
        facture = Facture.objects.select_for_update().get(pk=demande.objet_id)
        if facture.statut != StatutFacture.BROUILLON:
            raise ErreurValidation("La facture a déjà été soumise.")
        facture.type_remise = demande.donnees["type_remise"]
        facture.remise = Decimal(demande.donnees["remise"])
        from apps.ventes.services import _recalculer

        _recalculer(facture)
        facture.save(update_fields=["type_remise", "remise"])


def _refuser_objet(demande, motif):
    if demande.type_demande in {TypeDemande.FACTURE, TypeDemande.CREDIT}:
        facture = Facture.objects.select_for_update().get(pk=demande.objet_id)
        facture.statut = StatutFacture.REJETEE
        facture.motif_rejet = motif
        facture.save(update_fields=["statut", "motif_rejet", "date_modification"])
    elif demande.type_demande == TypeDemande.COMMANDE:
        from apps.approvisionnement.models import CommandeFournisseur, StatutCommande

        commande = CommandeFournisseur.objects.select_for_update().get(pk=demande.objet_id)
        commande.statut = StatutCommande.REJETEE
        commande.motif_rejet = motif
        commande.save(update_fields=["statut", "motif_rejet"])
