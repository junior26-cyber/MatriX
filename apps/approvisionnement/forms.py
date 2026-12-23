from django import forms

from apps.stock.models import Produit

from .models import Fournisseur


class FournisseurForm(forms.ModelForm):
    class Meta:
        model = Fournisseur
        fields = ["nom", "telephone", "email", "adresse"]


class CommandeForm(forms.Form):
    fournisseur = forms.ModelChoiceField(queryset=Fournisseur.objects.filter(actif=True), label="Fournisseur")


class LigneCommandeForm(forms.Form):
    produit = forms.ModelChoiceField(queryset=Produit.objects.filter(actif=True), label="Produit")
    quantite = forms.DecimalField(
        min_value=0.001, max_digits=12, decimal_places=3, label="Quantité commandée"
    )
    prix_unitaire = forms.DecimalField(
        min_value=0, max_digits=14, decimal_places=0, label="Prix unitaire estimé"
    )


class PreRemplirCommandeForm(forms.Form):
    fournisseur = forms.ModelChoiceField(
        queryset=Fournisseur.objects.filter(actif=True),
        label="Fournisseur pour le brouillon",
    )
    cible_jours = forms.IntegerField(
        min_value=7,
        max_value=90,
        initial=30,
        label="Couverture cible (jours)",
    )
