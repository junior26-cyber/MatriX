import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.ventes.models import Facture


class RegistreCaisse(models.Model):
    """Ligne singleton qui sérialise les opérations et l'arrêt de caisse."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)


class MoyenPaiement(models.TextChoices):
    ESPECES = "ESPECES", "Espèces"
    MOBILE_MONEY = "MOBILE_MONEY", "Mobile Money"
    CARTE = "CARTE", "Carte (simulation)"


class Paiement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facture = models.ForeignKey(Facture, on_delete=models.PROTECT, related_name="paiements")
    montant = models.DecimalField(max_digits=16, decimal_places=0)
    moyen = models.CharField(max_length=16, choices=MoyenPaiement.choices)
    reference_transaction = models.CharField(max_length=100, blank=True)
    cle_idempotence = models.UUIDField(unique=True)
    numero_recu = models.CharField(max_length=40, unique=True)
    date_heure = models.DateTimeField(auto_now_add=True, db_index=True)
    caissier = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="paiements_caisses"
    )

    class Meta:
        ordering = ["-date_heure"]
        constraints = [models.CheckConstraint(condition=Q(montant__gt=0), name="paiement_montant_positif")]


class MouvementCaisse(models.Model):
    class Type(models.TextChoices):
        RECETTE = "RECETTE", "Recette"
        DEPENSE = "DEPENSE", "Dépense"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type_mouvement = models.CharField(max_length=8, choices=Type.choices)
    montant = models.DecimalField(max_digits=16, decimal_places=0)
    motif = models.CharField(max_length=240)
    paiement = models.OneToOneField(
        Paiement, null=True, blank=True, on_delete=models.PROTECT, related_name="mouvement_caisse"
    )
    date_heure = models.DateTimeField(auto_now_add=True, db_index=True)
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        ordering = ["-date_heure"]
        constraints = [
            models.CheckConstraint(condition=Q(montant__gt=0), name="mouvement_caisse_montant_positif")
        ]


class ArretCaisse(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    jour = models.DateField(unique=True)
    totaux_par_moyen = models.JSONField(default=dict)
    total_recettes = models.DecimalField(max_digits=16, decimal_places=0, default=0)
    total_depenses = models.DecimalField(max_digits=16, decimal_places=0, default=0)
    date_arret = models.DateTimeField(auto_now_add=True)
    caissier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
