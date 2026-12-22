import uuid

from django.conf import settings
from django.db import models


class TypeDemande(models.TextChoices):
    FACTURE = "FACTURE", "Validation de facture"
    CREDIT = "CREDIT", "Vente à crédit"
    INVENTAIRE = "INVENTAIRE", "Écart d'inventaire"
    ANNULATION = "ANNULATION", "Annulation"
    COMMANDE = "COMMANDE", "Commande fournisseur"
    RECEPTION = "RECEPTION", "Réception fournisseur"
    REMISE = "REMISE", "Remise exceptionnelle"


class StatutDemande(models.TextChoices):
    EN_ATTENTE = "EN_ATTENTE", "En attente"
    ACCEPTEE = "ACCEPTEE", "Acceptée"
    REFUSEE = "REFUSEE", "Refusée"


class DemandeValidation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type_demande = models.CharField(max_length=16, choices=TypeDemande.choices, db_index=True)
    objet_id = models.CharField(max_length=64, db_index=True)
    statut = models.CharField(
        max_length=12, choices=StatutDemande.choices, default=StatutDemande.EN_ATTENTE, db_index=True
    )
    motif = models.CharField(max_length=240, blank=True)
    motif_decision = models.CharField(max_length=240, blank=True)
    donnees = models.JSONField(default=dict, blank=True)
    demandeur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="demandes_validation"
    )
    decideur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="decisions_validation",
    )
    date_creation = models.DateTimeField(auto_now_add=True, db_index=True)
    date_decision = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-date_creation"]
