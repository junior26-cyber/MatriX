"""Utilisateurs et profils métier MatriX."""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models


class Profil(models.TextChoices):
    VENTE = "VENTE", "Vente"
    STOCK = "STOCK", "Stock"
    CAISSE = "CAISSE", "Caisse"
    RESPONSABLE = "RESPONSABLE", "Responsable"


class GestionnaireUtilisateur(BaseUserManager):
    """Crée des utilisateurs avec identifiant et profil métier explicites."""

    use_in_migrations = True

    def create_user(self, identifiant: str, password: str | None = None, **extra_fields):
        if not identifiant:
            raise ValueError("Un identifiant est obligatoire.")
        utilisateur = self.model(identifiant=self.model.normalize_username(identifiant), **extra_fields)
        if password:
            utilisateur.set_password(password)
        else:
            utilisateur.set_unusable_password()
        utilisateur.save(using=self._db)
        return utilisateur

    def create_superuser(self, identifiant: str, password: str, **extra_fields):
        extra_fields.setdefault("nom_complet", identifiant)
        extra_fields.setdefault("profil", Profil.RESPONSABLE)
        extra_fields.setdefault("est_admin_technique", True)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("doit_changer_mdp", False)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True or extra_fields.get("is_superuser") is not True:
            raise ValueError("Un superutilisateur doit être staff et superuser.")
        return self.create_user(identifiant, password, **extra_fields)


class Utilisateur(AbstractBaseUser, PermissionsMixin):
    """Compte applicatif associé à un seul profil métier."""

    identifiant = models.CharField(max_length=150, unique=True, db_index=True)
    nom_complet = models.CharField(max_length=180)
    email = models.EmailField(blank=True)
    profil = models.CharField(max_length=16, choices=Profil.choices, default=Profil.VENTE, db_index=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    est_admin_technique = models.BooleanField(default=False)
    doit_changer_mdp = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    objects = GestionnaireUtilisateur()

    USERNAME_FIELD = "identifiant"
    REQUIRED_FIELDS = ["nom_complet"]

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["nom_complet", "identifiant"]

    def __str__(self) -> str:
        return f"{self.nom_complet} ({self.identifiant})"

    def get_full_name(self) -> str:
        return self.nom_complet

    def get_short_name(self) -> str:
        return self.nom_complet.split(maxsplit=1)[0]
