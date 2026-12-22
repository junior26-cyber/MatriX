from django import forms

from apps.clients.models import Client
from apps.stock.models import Produit

from .models import TypeDocument, TypeRemise


class DocumentForm(forms.Form):
    client = forms.ModelChoiceField(queryset=Client.objects.filter(actif=True), label="Client")
    type_document = forms.ChoiceField(
        choices=TypeDocument.choices, initial=TypeDocument.FACTURE, label="Type de document"
    )


class SelecteurProduit(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        produit = getattr(value, "instance", None)
        if produit is not None:
            option["attrs"].update(
                {
                    "data-prix": str(produit.prix_unitaire),
                    "data-stock": str(produit.quantite_stock),
                    "data-unite": produit.get_unite_display(),
                }
            )
        return option


class LigneForm(forms.Form):
    produit = forms.ModelChoiceField(
        queryset=Produit.objects.filter(actif=True),
        label="Produit",
        widget=SelecteurProduit(attrs={"data-product-selector": "true"}),
    )
    quantite = forms.DecimalField(min_value=0.001, max_digits=12, decimal_places=3, label="Quantité")


class RemiseForm(forms.Form):
    type_remise = forms.ChoiceField(choices=TypeRemise.choices, label="Type de remise")
    remise = forms.DecimalField(min_value=0, max_digits=14, decimal_places=2, label="Remise")
