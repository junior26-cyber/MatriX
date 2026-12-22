"""Services transactionnels du catalogue, des mouvements et des inventaires."""

from decimal import Decimal

from django.db import transaction
from django.db.models import F

from apps.journal.services import enregistrer_evenement

from .models import (
    Categorie,
    Inventaire,
    LigneInventaire,
    MouvementStock,
    Produit,
    StatutInventaire,
    TypeMouvement,
)


class ErreurStock(Exception):
    """Erreur métier liée aux quantités ou au catalogue."""


class InventaireVerrouille(ErreurStock):
    """L'inventaire a quitté l'état modifiable."""


def creer_categorie(libelle: str, utilisateur) -> Categorie:
    libelle = libelle.strip()
    if not libelle:
        raise ErreurStock("Le nom de la catégorie est obligatoire.")
    categorie = Categorie.objects.create(libelle=libelle)
    enregistrer_evenement(
        "CATEGORIE_CREEE", utilisateur=utilisateur, type_objet="Categorie", identifiant_objet=categorie.pk
    )
    return categorie


@transaction.atomic
def creer_produit(*, utilisateur, **valeurs) -> Produit:
    if valeurs.get("prix_unitaire", Decimal(-1)) < 0:
        raise ErreurStock("Le prix unitaire ne peut pas être négatif.")
    produit = Produit.objects.create(quantite_stock=Decimal(0), **valeurs)
    enregistrer_evenement(
        "PRODUIT_CREE",
        utilisateur=utilisateur,
        type_objet="Produit",
        identifiant_objet=produit.pk,
        details={"designation": produit.designation},
    )
    return produit


@transaction.atomic
def modifier_produit(*, produit: Produit, utilisateur, **valeurs) -> Produit:
    produit = Produit.objects.select_for_update().get(pk=produit.pk)
    for champ, valeur in valeurs.items():
        if champ == "quantite_stock":
            raise ErreurStock(
                "La quantité ne peut pas être modifiée directement. Passez par un mouvement validé."
            )
        setattr(produit, champ, valeur)
    produit.save(update_fields=list(valeurs))
    enregistrer_evenement(
        "PRODUIT_MODIFIE",
        utilisateur=utilisateur,
        type_objet="Produit",
        identifiant_objet=produit.pk,
        details={"champs": sorted(valeurs)},
    )
    return produit


@transaction.atomic
def enregistrer_mouvement(
    *,
    produit_id,
    type_mouvement: str,
    quantite: Decimal,
    motif: str,
    utilisateur,
    reference_type: str = "",
    reference_id: str = "",
) -> MouvementStock:
    """Applique un mouvement validé en verrouillant le produit et contrôlant le stock."""
    produit = Produit.objects.select_for_update().get(pk=produit_id)
    motif = motif.strip()
    if not motif:
        raise ErreurStock("Le motif du mouvement est obligatoire.")
    quantite = Decimal(quantite)
    if type_mouvement == TypeMouvement.AJUSTEMENT:
        delta = quantite
        if delta == 0:
            raise ErreurStock("Un ajustement doit modifier la quantité.")
    elif type_mouvement == TypeMouvement.ENTREE and quantite > 0:
        delta = quantite
    elif type_mouvement == TypeMouvement.SORTIE and quantite > 0:
        delta = -quantite
    else:
        raise ErreurStock("La quantité doit être positive pour une entrée ou une sortie.")
    if produit.quantite_stock + delta < 0:
        raise ErreurStock("Le mouvement rendrait le stock négatif.")
    Produit.objects.filter(pk=produit.pk).update(quantite_stock=F("quantite_stock") + delta)
    mouvement = MouvementStock.objects.create(
        produit=produit,
        type_mouvement=type_mouvement,
        quantite=quantite,
        motif=motif,
        utilisateur=utilisateur,
        reference_type=reference_type,
        reference_id=str(reference_id),
    )
    enregistrer_evenement(
        "MOUVEMENT_STOCK",
        utilisateur=utilisateur,
        type_objet="MouvementStock",
        identifiant_objet=mouvement.pk,
        details={"produit": str(produit.pk), "type": type_mouvement, "quantite": str(quantite)},
    )
    return mouvement


@transaction.atomic
def creer_inventaire(*, utilisateur) -> Inventaire:
    inventaire = Inventaire.objects.create(createur=utilisateur)
    produits = Produit.objects.filter(actif=True).order_by("pk")
    LigneInventaire.objects.bulk_create(
        [
            LigneInventaire(
                inventaire=inventaire,
                produit=produit,
                quantite_theorique=produit.quantite_stock,
            )
            for produit in produits
        ]
    )
    enregistrer_evenement(
        "INVENTAIRE_CREE",
        utilisateur=utilisateur,
        type_objet="Inventaire",
        identifiant_objet=inventaire.pk,
        details={"nombre_produits": produits.count()},
    )
    return inventaire


@transaction.atomic
def enregistrer_comptage(
    *, inventaire_id, produit_id, quantite_comptee: Decimal, utilisateur
) -> LigneInventaire:
    inventaire = Inventaire.objects.select_for_update().get(pk=inventaire_id)
    if inventaire.statut != StatutInventaire.EN_COURS:
        raise InventaireVerrouille("Cet inventaire n'accepte plus de comptage.")
    quantite_comptee = Decimal(quantite_comptee)
    if quantite_comptee < 0:
        raise ErreurStock("Une quantité comptée ne peut pas être négative.")
    ligne = LigneInventaire.objects.select_for_update().get(inventaire=inventaire, produit_id=produit_id)
    ligne.quantite_comptee = quantite_comptee
    ligne.save(update_fields=["quantite_comptee"])
    enregistrer_evenement(
        "COMPTAGE_INVENTAIRE",
        utilisateur=utilisateur,
        type_objet="Inventaire",
        identifiant_objet=inventaire.pk,
        details={"produit": str(produit_id), "quantite_comptee": str(quantite_comptee)},
    )
    return ligne


@transaction.atomic
def identifier_ecarts(*, inventaire_id, utilisateur) -> Inventaire:
    inventaire = Inventaire.objects.select_for_update().get(pk=inventaire_id)
    if inventaire.statut != StatutInventaire.EN_COURS:
        raise InventaireVerrouille("Seul un inventaire en cours peut être soumis.")
    lignes = list(inventaire.lignes.select_related("produit").order_by("produit_id"))
    if not lignes:
        raise ErreurStock("L'inventaire ne contient aucun produit.")
    if any(ligne.quantite_comptee is None for ligne in lignes):
        raise ErreurStock("Comptez tous les produits actifs avant de soumettre l'inventaire.")
    produits = {
        produit.pk: produit
        for produit in Produit.objects.select_for_update().filter(
            pk__in=[ligne.produit_id for ligne in lignes]
        )
    }
    if len(produits) != len(lignes):
        raise ErreurStock("Le catalogue a changé depuis la création de l'inventaire. Recréez l'inventaire.")
    ids_inventaire = {ligne.produit_id for ligne in lignes}
    ids_actifs = set(Produit.objects.filter(actif=True).values_list("pk", flat=True))
    if ids_inventaire != ids_actifs:
        raise ErreurStock("Le catalogue a changé depuis la création de l'inventaire. Recréez l'inventaire.")
    for ligne in lignes:
        ligne.quantite_theorique = produits[ligne.produit_id].quantite_stock
        ligne.ecart = ligne.quantite_comptee - ligne.quantite_theorique
        ligne.save(update_fields=["quantite_theorique", "ecart"])
    inventaire.statut = StatutInventaire.ECARTS_IDENTIFIES
    inventaire.save(update_fields=["statut"])
    enregistrer_evenement(
        "INVENTAIRE_SOUMIS",
        utilisateur=utilisateur,
        type_objet="Inventaire",
        identifiant_objet=inventaire.pk,
        details={"ecarts": sum(ligne.ecart != 0 for ligne in lignes)},
    )
    return inventaire
