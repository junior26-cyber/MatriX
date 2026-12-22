from django import forms

from apps.clients.models import Client
from apps.stock.models import Produit

from .models import TypeDocument, TypeRemise


class DocumentForm(forms.Form):
    client = forms.ModelChoiceField(queryset=Client.objects.filter(actif=True), label="Client")
    type_document = forms.ChoiceField(
        choices=TypeDocument.choices, initial=TypeDocument.FACTURE, label="Type de document"
    )


class LigneForm(forms.Form):
    produit = forms.ModelChoiceField(queryset=Produit.objects.filter(actif=True), label="Produit")
    quantite = forms.DecimalField(min_value=0.001, max_digits=12, decimal_places=3, label="Quantité")


class RemiseForm(forms.Form):
    type_remise = forms.ChoiceField(choices=TypeRemise.choices, label="Type de remise")
    remise = forms.DecimalField(min_value=0, max_digits=14, decimal_places=2, label="Remise")
