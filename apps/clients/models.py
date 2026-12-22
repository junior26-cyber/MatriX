import uuid

from django.db import models


class TypeClient(models.TextChoices):
    PARTICULIER = "PARTICULIER", "Particulier"
    APPEL_OFFRES = "APPEL_OFFRES", "Appel d'offres"


class Client(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nom = models.CharField(max_length=180, db_index=True)
    telephone = models.CharField(max_length=30, blank=True)
    adresse = models.CharField(max_length=240, blank=True)
    type_client = models.CharField(max_length=16, choices=TypeClient.choices, default=TypeClient.PARTICULIER)
    actif = models.BooleanField(default=True, db_index=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nom"]

    def __str__(self):
        return self.nom
