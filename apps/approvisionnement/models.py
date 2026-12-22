import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.stock.models import Produit


class Fournisseur(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nom = models.CharField(max_length=180, unique=True)
    telephone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    adresse = models.CharField(max_length=240, blank=True)
    actif = models.BooleanField(default=True)

    class Meta:
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class StatutCommande(models.TextChoices):
    BROUILLON = "BROUILLON", "Brouillon"
    EN_ATTENTE_VALIDATION = "EN_ATTENTE_VALIDATION", "En attente de validation"
    VALIDEE = "VALIDEE", "Validée"
    REJETEE = "REJETEE", "Rejetée"
    RECEPTIONNEE = "RECEPTIONNEE", "Réceptionnée"


class CommandeFournisseur(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    numero = models.CharField(max_length=36, unique=True)
    fournisseur = models.ForeignKey(Fournisseur, on_delete=models.PROTECT, related_name="commandes")
    statut = models.CharField(
        max_length=24, choices=StatutCommande.choices, default=StatutCommande.BROUILLON, db_index=True
    )
    createur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="commandes_fournisseur"
    )
    motif_rejet = models.CharField(max_length=240, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-date_creation"]


class LigneCommande(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    commande = models.ForeignKey(CommandeFournisseur, on_delete=models.CASCADE, related_name="lignes")
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, related_name="lignes_commande")
    quantite_commandee = models.DecimalField(max_digits=12, decimal_places=3)
    quantite_recue = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    prix_unitaire = models.DecimalField(max_digits=14, decimal_places=0, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["commande", "produit"], name="commande_produit_unique"),
            models.CheckConstraint(condition=Q(quantite_commandee__gt=0), name="commande_quantite_positive"),
            models.CheckConstraint(
                condition=Q(quantite_recue__gte=0), name="commande_quantite_recue_non_negative"
            ),
        ]


class Reception(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    commande = models.ForeignKey(CommandeFournisseur, on_delete=models.PROTECT, related_name="receptions")
    numero = models.CharField(max_length=40, unique=True)
    createur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="receptions_creees"
    )
    date_creation = models.DateTimeField(auto_now_add=True)
    validee = models.BooleanField(default=False)
    motif_ecart = models.CharField(max_length=240, blank=True)


class LigneReception(models.Model):
    reception = models.ForeignKey(Reception, on_delete=models.CASCADE, related_name="lignes")
    ligne_commande = models.ForeignKey(LigneCommande, on_delete=models.PROTECT, related_name="receptions")
    quantite_recue = models.DecimalField(max_digits=12, decimal_places=3)
    ecart = models.DecimalField(max_digits=12, decimal_places=3, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["reception", "ligne_commande"], name="reception_ligne_unique"),
            models.CheckConstraint(condition=Q(quantite_recue__gt=0), name="reception_quantite_positive"),
        ]
