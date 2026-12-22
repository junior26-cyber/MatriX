"""Catalogue, mouvements et inventaires des produits."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Unite(models.TextChoices):
    SAC = "SAC", "Sac"
    KG = "KG", "Kilogramme"
    TONNE = "TONNE", "Tonne"
    BARRE = "BARRE", "Barre"
    M2 = "M2", "m²"
    PIECE = "PIECE", "Pièce"
    LITRE = "LITRE", "Litre"
    M3 = "M3", "m³"
    ROULEAU = "ROULEAU", "Rouleau"


class Categorie(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    libelle = models.CharField(max_length=100, unique=True)
    actif = models.BooleanField(default=True)

    class Meta:
        ordering = ["libelle"]
        verbose_name = "catégorie"
        verbose_name_plural = "catégories"

    def __str__(self) -> str:
        return self.libelle


class Produit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    designation = models.CharField(max_length=180, db_index=True)
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT, related_name="produits")
    unite = models.CharField(max_length=12, choices=Unite.choices)
    prix_unitaire = models.DecimalField(max_digits=14, decimal_places=0)
    quantite_stock = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    seuil_alerte = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    actif = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["designation"]
        indexes = [models.Index(fields=["actif", "categorie"])]
        constraints = [
            models.CheckConstraint(condition=Q(prix_unitaire__gte=0), name="produit_prix_non_negatif"),
            models.CheckConstraint(condition=Q(quantite_stock__gte=0), name="produit_stock_non_negatif"),
            models.CheckConstraint(condition=Q(seuil_alerte__gte=0), name="produit_seuil_non_negatif"),
        ]

    def __str__(self) -> str:
        return self.designation

    @property
    def sous_seuil(self) -> bool:
        return self.quantite_stock <= self.seuil_alerte


class TypeMouvement(models.TextChoices):
    ENTREE = "ENTREE", "Entrée"
    SORTIE = "SORTIE", "Sortie"
    AJUSTEMENT = "AJUSTEMENT", "Ajustement"


class MouvementStock(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, related_name="mouvements")
    type_mouvement = models.CharField(max_length=12, choices=TypeMouvement.choices, db_index=True)
    quantite = models.DecimalField(max_digits=12, decimal_places=3)
    date_heure = models.DateTimeField(auto_now_add=True, db_index=True)
    motif = models.CharField(max_length=240)
    reference_type = models.CharField(max_length=40, blank=True)
    reference_id = models.CharField(max_length=64, blank=True)
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        ordering = ["-date_heure", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(type_mouvement=TypeMouvement.AJUSTEMENT) | Q(quantite__gt=0),
                name="mouvement_quantite_positive_hors_ajustement",
            )
        ]


class StatutInventaire(models.TextChoices):
    EN_COURS = "EN_COURS", "En cours"
    ECARTS_IDENTIFIES = "ECARTS_IDENTIFIES", "Écarts identifiés"
    VALIDE = "VALIDE", "Validé"


class Inventaire(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    date_creation = models.DateTimeField(auto_now_add=True, db_index=True)
    statut = models.CharField(
        max_length=24, choices=StatutInventaire.choices, default=StatutInventaire.EN_COURS, db_index=True
    )
    createur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="inventaires_crees"
    )
    validateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="inventaires_valides",
    )

    class Meta:
        ordering = ["-date_creation"]


class LigneInventaire(models.Model):
    inventaire = models.ForeignKey(Inventaire, on_delete=models.CASCADE, related_name="lignes")
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, related_name="lignes_inventaire")
    quantite_theorique = models.DecimalField(max_digits=12, decimal_places=3)
    quantite_comptee = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    ecart = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)

    class Meta:
        ordering = ["produit__designation"]
        constraints = [
            models.UniqueConstraint(fields=["inventaire", "produit"], name="inventaire_produit_unique"),
            models.CheckConstraint(
                condition=Q(quantite_theorique__gte=0), name="ligne_inventaire_theorique_non_negative"
            ),
            models.CheckConstraint(
                condition=Q(quantite_comptee__isnull=True) | Q(quantite_comptee__gte=0),
                name="ligne_inventaire_comptee_non_negative",
            ),
        ]
