import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.clients.models import Client
from apps.stock.models import Produit


class TypeDocument(models.TextChoices):
    DEVIS = "DEVIS", "Devis"
    PRO_FORMA = "PRO_FORMA", "Pro forma"
    FACTURE = "FACTURE", "Facture"


class StatutFacture(models.TextChoices):
    BROUILLON = "BROUILLON", "Brouillon"
    EN_ATTENTE_VALIDATION = "EN_ATTENTE_VALIDATION", "En attente de validation"
    VALIDEE = "VALIDEE", "Validée"
    REJETEE = "REJETEE", "Rejetée"
    PAYEE = "PAYEE", "Payée"
    A_CREDIT = "A_CREDIT", "À crédit"
    SOLDEE = "SOLDEE", "Soldée"
    ANNULEE = "ANNULEE", "Annulée"


class TypeRemise(models.TextChoices):
    AUCUNE = "AUCUNE", "Aucune"
    POURCENT = "POURCENT", "Pourcentage"
    MONTANT = "MONTANT", "Montant fixe"


class Facture(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    numero = models.CharField(max_length=32, unique=True, null=True, blank=True)
    type_document = models.CharField(
        max_length=12, choices=TypeDocument.choices, default=TypeDocument.FACTURE, db_index=True
    )
    statut = models.CharField(
        max_length=24, choices=StatutFacture.choices, default=StatutFacture.BROUILLON, db_index=True
    )
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="factures")
    createur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="factures_creees"
    )
    validateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="factures_validees",
    )
    document_source = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="conversions"
    )
    type_remise = models.CharField(max_length=12, choices=TypeRemise.choices, default=TypeRemise.AUCUNE)
    remise = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_brut = models.DecimalField(max_digits=16, decimal_places=0, default=0)
    montant_remise = models.DecimalField(max_digits=16, decimal_places=0, default=0)
    total_net = models.DecimalField(max_digits=16, decimal_places=0, default=0)
    montant_restant_du = models.DecimalField(max_digits=16, decimal_places=0, default=0)
    motif_rejet = models.CharField(max_length=240, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True, db_index=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date_creation"]
        constraints = [
            models.CheckConstraint(condition=Q(remise__gte=0), name="facture_remise_non_negative"),
            models.CheckConstraint(condition=Q(total_net__gte=0), name="facture_total_non_negative"),
            models.CheckConstraint(
                condition=Q(montant_restant_du__gte=0), name="facture_restant_du_non_negatif"
            ),
        ]


class LigneFacture(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facture = models.ForeignKey(Facture, on_delete=models.CASCADE, related_name="lignes")
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, related_name="lignes_facture")
    designation = models.CharField(max_length=180)
    unite = models.CharField(max_length=12)
    quantite = models.DecimalField(max_digits=12, decimal_places=3)
    prix_unitaire = models.DecimalField(max_digits=14, decimal_places=0)
    total_ligne = models.DecimalField(max_digits=16, decimal_places=0)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=Q(quantite__gt=0), name="ligne_facture_quantite_positive"),
            models.CheckConstraint(condition=Q(prix_unitaire__gte=0), name="ligne_facture_prix_non_negatif"),
        ]


class SequenceDocument(models.Model):
    type_document = models.CharField(max_length=12, choices=TypeDocument.choices)
    annee = models.PositiveSmallIntegerField()
    dernier_numero = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["type_document", "annee"], name="sequence_document_type_annee_unique"
            )
        ]
