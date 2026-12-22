"""Formulaires de saisie du catalogue et des inventaires."""

from django import forms

from .models import Categorie, LigneInventaire, Produit


class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categorie
        fields = ["libelle"]
        labels = {"libelle": "Nom de la catégorie"}


class ProduitForm(forms.ModelForm):
    class Meta:
        model = Produit
        fields = ["designation", "categorie", "unite", "prix_unitaire", "seuil_alerte", "actif"]
        labels = {
            "designation": "Désignation",
            "categorie": "Catégorie",
            "unite": "Unité",
            "prix_unitaire": "Prix unitaire (FCFA)",
            "seuil_alerte": "Seuil d'alerte",
            "actif": "Produit actif",
        }
        widgets = {
            "prix_unitaire": forms.NumberInput(attrs={"min": "0", "step": "1"}),
            "seuil_alerte": forms.NumberInput(attrs={"min": "0", "step": "0.001"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["categorie"].queryset = Categorie.objects.filter(actif=True)
        self.fields["prix_unitaire"].min_value = 0
        self.fields["seuil_alerte"].min_value = 0


class ComptageForm(forms.Form):
    ligne = forms.ModelChoiceField(queryset=LigneInventaire.objects.none(), label="Produit à compter")
    quantite_comptee = forms.DecimalField(
        min_value=0, max_digits=12, decimal_places=3, label="Quantité comptée"
    )

    def __init__(self, *args, inventaire, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ligne"].queryset = inventaire.lignes.filter(
            quantite_comptee__isnull=True
        ).select_related("produit")
        self.fields["ligne"].label_from_instance = lambda ligne: (
            f"{ligne.produit.designation} — théorique : {ligne.quantite_theorique}"
        )
