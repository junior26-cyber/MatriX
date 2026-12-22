from uuid import uuid4

from django import forms

from .models import MoyenPaiement


class PaiementForm(forms.Form):
    montant = forms.DecimalField(min_value=1, max_digits=16, decimal_places=0, label="Montant (FCFA)")
    moyen = forms.ChoiceField(
        choices=MoyenPaiement.choices, label="Moyen de paiement", widget=forms.RadioSelect
    )
    reference_transaction = forms.CharField(max_length=100, required=False, label="Référence (si nécessaire)")
    cle_idempotence = forms.UUIDField(widget=forms.HiddenInput, initial=uuid4)


class DepenseForm(forms.Form):
    montant = forms.DecimalField(min_value=1, max_digits=16, decimal_places=0, label="Montant (FCFA)")
    motif = forms.CharField(max_length=240, label="Motif")
