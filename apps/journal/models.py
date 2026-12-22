"""Journal d'audit append-only avec empreintes SHA-256 chaînées."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class JournalAudit(models.Model):
    date_heure = models.DateTimeField(default=timezone.now, db_index=True)
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    identifiant_utilisateur = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=80, db_index=True)
    type_objet = models.CharField(max_length=100, blank=True)
    identifiant_objet = models.CharField(max_length=100, blank=True)
    details = models.JSONField(default=dict, blank=True)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)
    empreinte_precedente = models.CharField(max_length=64, blank=True)
    empreinte = models.CharField(max_length=64, unique=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "entrée d'audit"
        verbose_name_plural = "entrées d'audit"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("Le journal d'audit est append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Une entrée du journal d'audit ne peut pas être supprimée.")
