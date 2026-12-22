"""Formulaires de sécurité et d'administration des comptes."""

from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import validate_password

from .models import Utilisateur


class CreationUtilisateurForm(forms.ModelForm):
    mot_de_passe = forms.CharField(widget=forms.PasswordInput, min_length=12, label="Mot de passe provisoire")

    class Meta:
        model = Utilisateur
        fields = ["identifiant", "nom_complet", "email", "profil", "est_admin_technique"]

    def clean_mot_de_passe(self):
        mot_de_passe = self.cleaned_data["mot_de_passe"]
        candidat = Utilisateur(
            identifiant=self.cleaned_data.get("identifiant", ""),
            nom_complet=self.cleaned_data.get("nom_complet", ""),
        )
        validate_password(mot_de_passe, candidat)
        return mot_de_passe

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        utilisateur.set_password(self.cleaned_data["mot_de_passe"])
        utilisateur.doit_changer_mdp = True
        utilisateur.is_staff = False
        if commit:
            utilisateur.save()
        return utilisateur


class ReinitialisationMotDePasseForm(forms.Form):
    mot_de_passe = forms.CharField(
        widget=forms.PasswordInput, min_length=12, label="Nouveau mot de passe provisoire"
    )

    def __init__(self, *args, utilisateur: Utilisateur, **kwargs):
        super().__init__(*args, **kwargs)
        self.utilisateur = utilisateur

    def clean_mot_de_passe(self):
        mot_de_passe = self.cleaned_data["mot_de_passe"]
        validate_password(mot_de_passe, self.utilisateur)
        return mot_de_passe


class ChangementMotDePasseForm(PasswordChangeForm):
    pass


class CodeTOTPForm(forms.Form):
    code = forms.CharField(label="Code à 6 chiffres ou code de secours", max_length=16, min_length=6)

    def clean_code(self):
        code = self.cleaned_data["code"].strip().replace(" ", "")
        if not code.isdigit() and not (6 <= len(code) <= 16):
            raise forms.ValidationError("Saisissez le code de votre application d'authentification.")
        return code
