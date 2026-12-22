from decimal import Decimal
from uuid import uuid4

from django.db import transaction

from apps.journal.services import enregistrer_evenement
from apps.stock.models import TypeMouvement
from apps.stock.services import enregistrer_mouvement
from apps.validations.models import TypeDemande
from apps.validations.services import creer_demande

from .models import (
    CommandeFournisseur,
    Fournisseur,
    LigneCommande,
    LigneReception,
    Reception,
    StatutCommande,
)


class ErreurApprovisionnement(Exception):
    pass


@transaction.atomic
def creer_fournisseur(*, nom, utilisateur, telephone="", email="", adresse=""):
    nom = nom.strip()
    if not nom:
        raise ErreurApprovisionnement("Le nom du fournisseur est obligatoire.")
    fournisseur = Fournisseur.objects.create(
        nom=nom, telephone=telephone.strip(), email=email.strip(), adresse=adresse.strip()
    )
    enregistrer_evenement(
        "FOURNISSEUR_CREE",
        utilisateur=utilisateur,
        type_objet="Fournisseur",
        identifiant_objet=fournisseur.pk,
    )
    return fournisseur


@transaction.atomic
def creer_commande(*, fournisseur, utilisateur):
    commande = CommandeFournisseur.objects.create(
        numero=f"CMD-{uuid4().hex[:10].upper()}", fournisseur=fournisseur, createur=utilisateur
    )
    enregistrer_evenement(
        "COMMANDE_FOURNISSEUR_CREEE",
        utilisateur=utilisateur,
        type_objet="CommandeFournisseur",
        identifiant_objet=commande.pk,
    )
    return commande


@transaction.atomic
def ajouter_ligne_commande(*, commande_id, produit, quantite, prix_unitaire=0):
    commande = CommandeFournisseur.objects.select_for_update().get(pk=commande_id)
    quantite = Decimal(quantite)
    prix_unitaire = Decimal(prix_unitaire)
    if commande.statut != StatutCommande.BROUILLON or quantite <= 0 or prix_unitaire < 0:
        raise ErreurApprovisionnement("La commande doit être un brouillon et les valeurs positives.")
    ligne, _ = LigneCommande.objects.update_or_create(
        commande=commande,
        produit=produit,
        defaults={"quantite_commandee": quantite, "prix_unitaire": prix_unitaire},
    )
    return ligne


@transaction.atomic
def soumettre_commande(*, commande_id, utilisateur):
    commande = CommandeFournisseur.objects.select_for_update().get(pk=commande_id)
    if (
        commande.createur_id != utilisateur.pk
        or commande.statut != StatutCommande.BROUILLON
        or not commande.lignes.exists()
    ):
        raise ErreurApprovisionnement("Seul le créateur peut soumettre une commande complète en brouillon.")
    commande.statut = StatutCommande.EN_ATTENTE_VALIDATION
    commande.save(update_fields=["statut"])
    creer_demande(type_demande=TypeDemande.COMMANDE, objet_id=commande.pk, demandeur=utilisateur)
    return commande


@transaction.atomic
def creer_reception(*, commande_id, quantites, utilisateur, motif_ecart=""):
    commande = CommandeFournisseur.objects.select_for_update().get(pk=commande_id)
    if commande.statut != StatutCommande.VALIDEE:
        raise ErreurApprovisionnement("Seule une commande validée peut être réceptionnée.")
    reception = Reception.objects.create(
        commande=commande,
        numero=f"REC-F-{uuid4().hex[:10].upper()}",
        createur=utilisateur,
        motif_ecart=motif_ecart.strip(),
    )
    has_ecart = False
    for ligne_id, qte_brute in quantites.items():
        ligne = LigneCommande.objects.select_for_update().get(pk=ligne_id, commande=commande)
        qte = Decimal(qte_brute)
        restant = ligne.quantite_commandee - ligne.quantite_recue
        if qte < 0 or qte > restant:
            raise ErreurApprovisionnement("La quantité reçue dépasse le reliquat commandé.")
        if qte == 0:
            continue
        ecart = qte - restant
        has_ecart |= ecart != 0
        LigneReception.objects.create(
            reception=reception, ligne_commande=ligne, quantite_recue=qte, ecart=ecart
        )
    if not reception.lignes.exists():
        raise ErreurApprovisionnement("Saisissez au moins une quantité reçue.")
    if has_ecart and not reception.motif_ecart:
        raise ErreurApprovisionnement("Un motif est obligatoire lorsqu'un écart est constaté.")
    creer_demande(
        type_demande=TypeDemande.RECEPTION,
        objet_id=reception.pk,
        demandeur=utilisateur,
        motif=reception.motif_ecart,
    )
    enregistrer_evenement(
        "RECEPTION_SAISIEE", utilisateur=utilisateur, type_objet="Reception", identifiant_objet=reception.pk
    )
    return reception


@transaction.atomic
def valider_reception(*, reception_id, utilisateur):
    reception = Reception.objects.select_for_update().select_related("commande").get(pk=reception_id)
    if reception.validee:
        raise ErreurApprovisionnement("Cette réception est déjà validée.")
    commande = CommandeFournisseur.objects.select_for_update().get(pk=reception.commande_id)
    for ligne_reception in reception.lignes.select_related("ligne_commande__produit"):
        ligne = LigneCommande.objects.select_for_update().get(pk=ligne_reception.ligne_commande_id)
        if ligne.quantite_recue + ligne_reception.quantite_recue > ligne.quantite_commandee:
            raise ErreurApprovisionnement("Le cumul reçu dépasse la quantité commandée.")
        if ligne_reception.quantite_recue:
            enregistrer_mouvement(
                produit_id=ligne.produit_id,
                type_mouvement=TypeMouvement.ENTREE,
                quantite=ligne_reception.quantite_recue,
                motif=f"Réception {reception.numero}",
                utilisateur=utilisateur,
                reference_type="RECEPTION",
                reference_id=str(reception.pk),
            )
        ligne.quantite_recue += ligne_reception.quantite_recue
        ligne.save(update_fields=["quantite_recue"])
    reception.validee = True
    reception.save(update_fields=["validee"])
    toutes_recues = all(l.quantite_recue >= l.quantite_commandee for l in commande.lignes.all())
    if toutes_recues:
        commande.statut = StatutCommande.RECEPTIONNEE
        commande.save(update_fields=["statut"])
    enregistrer_evenement(
        "RECEPTION_VALIDEE",
        utilisateur=utilisateur,
        type_objet="Reception",
        identifiant_objet=reception.pk,
        details={"commande": str(commande.pk)},
    )
    return reception
